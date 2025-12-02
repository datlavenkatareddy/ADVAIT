const express = require('express');
const http = require('http');
const socketIo = require('socket.io');
const cors = require('cors');
const crypto = require('crypto');
const QRCode = require('qrcode');

const app = express();
const server = http.createServer(app);

// Configure Socket.IO with CORS
const io = socketIo(server, {
  cors: {
    origin: ["http://localhost:3000", "http://localhost:5173"],
    methods: ["GET", "POST"],
    credentials: true
  },
  transports: ['websocket', 'polling']
});

// Middleware
app.use(cors());
app.use(express.json());

// In-memory storage (use Redis in production)
const rooms = new Map();
const devicePairs = new Map();
const activeStreams = new Map();

// Generate pairing code
function generatePairingCode() {
  return crypto.randomBytes(3).toString('hex').toUpperCase();
}

// Generate QR code for pairing
app.post('/pair', async (req, res) => {
  try {
    const { deviceType } = req.body;
    const pairingCode = generatePairingCode();
    const sessionId = crypto.randomUUID();

    // Store pairing info (expires in 5 minutes)
    devicePairs.set(pairingCode, {
      sessionId,
      deviceType,
      createdAt: Date.now(),
      expiresAt: Date.now() + (5 * 60 * 1000), // 5 minutes
      paired: false
    });

    // Generate QR code data
    const qrData = JSON.stringify({
      sessionId,
      pairingCode,
      serverUrl: process.env.SERVER_URL || 'http://localhost:3001'
    });

    // Generate QR code as data URL
    const qrCodeUrl = await QRCode.toDataURL(qrData);

    res.json({
      pairingCode,
      sessionId,
      qrCode: qrCodeUrl,
      expiresIn: 300 // seconds
    });

  } catch (error) {
    console.error('Pairing code generation failed:', error);
    res.status(500).json({ error: 'Failed to generate pairing code' });
  }
});

// Socket.IO connection handling
io.on('connection', (socket) => {
  console.log(`Client connected: ${socket.id}`);

  // Device pairing
  socket.on('pair_device', (data) => {
    const { pairingCode, deviceType } = data;

    const pairingInfo = devicePairs.get(pairingCode);

    if (!pairingInfo) {
      socket.emit('pairing_failed', { reason: 'Invalid pairing code' });
      return;
    }

    if (Date.now() > pairingInfo.expiresAt) {
      devicePairs.delete(pairingCode);
      socket.emit('pairing_failed', { reason: 'Pairing code expired' });
      return;
    }

    // Update pairing info
    pairingInfo.paired = true;
    pairingInfo.socketId = socket.id;
    pairingInfo.deviceType = deviceType;

    socket.emit('paired', {
      sessionId: pairingInfo.sessionId,
      deviceType: pairingInfo.deviceType
    });

    console.log(`Device paired: ${socket.id} (${deviceType})`);
  });

  // Join room for WebRTC signaling
  socket.on('join_room', (data) => {
    const { roomId, deviceType } = data;

    socket.join(roomId);

    // Initialize room if it doesn't exist
    if (!rooms.has(roomId)) {
      rooms.set(roomId, {
        id: roomId,
        participants: new Map(),
        createdAt: Date.now()
      });
    }

    const room = rooms.get(roomId);
    room.participants.set(socket.id, {
      id: socket.id,
      deviceType,
      joinedAt: Date.now()
    });

    // Notify others in room
    socket.to(roomId).emit('user_joined', {
      userId: socket.id,
      deviceType,
      participantCount: room.participants.size
    });

    console.log(`User ${socket.id} joined room ${roomId} as ${deviceType}`);
  });

  // WebRTC signaling
  socket.on('offer', (data) => {
    const { offer, roomId, targetDevice } = data;

    if (targetDevice) {
      // Send to specific device
      io.to(targetDevice).emit('offer', {
        offer,
        from: socket.id,
        roomId
      });
    } else {
      // Send to all others in room
      socket.to(roomId).emit('offer', {
        offer,
        from: socket.id,
        roomId
      });
    }
  });

  socket.on('answer', (data) => {
    const { answer, roomId, targetId } = data;
    io.to(targetId).emit('answer', {
      answer,
      from: socket.id,
      roomId
    });
  });

  socket.on('ice_candidate', (data) => {
    const { candidate, roomId, targetId } = data;

    if (targetId) {
      io.to(targetId).emit('ice_candidate', {
        candidate,
        from: socket.id,
        roomId
      });
    } else {
      socket.to(roomId).emit('ice_candidate', {
        candidate,
        from: socket.id,
        roomId
      });
    }
  });

  // Stream status updates
  socket.on('stream_started', (data) => {
    const { roomId, streamType, deviceType } = data;

    activeStreams.set(`${roomId}_${socket.id}`, {
      streamType,
      deviceType,
      startedAt: Date.now()
    });

    socket.to(roomId).emit('stream_status', {
      userId: socket.id,
      streamType,
      deviceType,
      status: 'started'
    });
  });

  socket.on('stream_stopped', (data) => {
    const { roomId } = data;

    activeStreams.delete(`${roomId}_${socket.id}`);

    socket.to(roomId).emit('stream_status', {
      userId: socket.id,
      status: 'stopped'
    });
  });

  // Heartbeat for connection monitoring
  socket.on('heartbeat', (data) => {
    socket.emit('heartbeat_response', {
      timestamp: Date.now(),
      serverTime: new Date().toISOString()
    });
  });

  // Handle disconnection
  socket.on('disconnect', () => {
    console.log(`Client disconnected: ${socket.id}`);

    // Clean up from rooms
    for (const [roomId, room] of rooms) {
      if (room.participants.has(socket.id)) {
        room.participants.delete(socket.id);

        // Notify others
        socket.to(roomId).emit('user_left', {
          userId: socket.id,
          participantCount: room.participants.size
        });

        // Clean up empty rooms
        if (room.participants.size === 0) {
          rooms.delete(roomId);
        }
      }
    }

    // Clean up active streams
    for (const [streamKey, stream] of activeStreams) {
      if (streamKey.includes(socket.id)) {
        activeStreams.delete(streamKey);
      }
    }

    // Clean up expired pairing codes
    for (const [code, info] of devicePairs) {
      if (info.socketId === socket.id || Date.now() > info.expiresAt) {
        devicePairs.delete(code);
      }
    }
  });
});

// Health check endpoint
app.get('/health', (req, res) => {
  res.json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    activeRooms: rooms.size,
    activeStreams: activeStreams.size,
    connectedClients: io.engine.clientsCount
  });
});

// Get room info
app.get('/rooms/:roomId', (req, res) => {
  const { roomId } = req.params;
  const room = rooms.get(roomId);

  if (!room) {
    return res.status(404).json({ error: 'Room not found' });
  }

  res.json({
    id: room.id,
    participantCount: room.participants.size,
    participants: Array.from(room.participants.values()).map(p => ({
      id: p.id,
      deviceType: p.deviceType,
      joinedAt: p.joinedAt
    })),
    createdAt: room.createdAt
  });
});

// Cleanup expired pairing codes periodically
setInterval(() => {
  const now = Date.now();
  for (const [code, info] of devicePairs) {
    if (now > info.expiresAt) {
      devicePairs.delete(code);
    }
  }
}, 60000); // Clean up every minute

// Start server
const PORT = process.env.PORT || 3001;
server.listen(PORT, () => {
  console.log(`Signaling server running on port ${PORT}`);
  console.log(`Health check: http://localhost:${PORT}/health`);
});

// Graceful shutdown
process.on('SIGTERM', () => {
  console.log('SIGTERM received, shutting down gracefully');
  server.close(() => {
    console.log('Server closed');
    process.exit(0);
  });
});

process.on('SIGINT', () => {
  console.log('SIGINT received, shutting down gracefully');
  server.close(() => {
    console.log('Server closed');
    process.exit(0);
  });
});
