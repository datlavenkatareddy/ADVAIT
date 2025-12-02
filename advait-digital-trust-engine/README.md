# ADVAIT Digital Trust Engine

AI-powered real-time video anomaly & impersonation detection platform for digital identity verification.

## 🚀 Features

### AI/ML Modules
- **Deepfake Detector**: XceptionNet + ViT temporal analysis
- **Spoof Detector**: 2D/3D mask detection with motion analysis
- **rPPG Pulse Engine**: POS + Chrominance + FFT + SNR validation
- **Lip-Audio Synchrony**: LipNet + Wav2Vec2 correlation analysis
- **Micro-Expression Polygraph**: CNN + LSTM emotion analysis
- **Gaze & Distraction Engine**: Attention monitoring & behavioral analysis
- **Room Guardian**: YOLOv8 person detection + optical flow analysis
- **Fusion Transformer**: Multi-modal integrity score (0-100)

### Frontend (React + WebRTC)
- Real-time webcam capture with ONNX Runtime Web edge processing
- Client-side liveness detection (blink, face presence, lip movement)
- Dual-device QR pairing for enhanced security
- WebRTC streaming with Socket.IO signaling
- Progressive Web App (PWA) support

### Backend Architecture
- **FastAPI GPU Services**: Containerized AI microservices with TensorRT optimization
- **Node.js Signaling Server**: WebRTC signaling with device pairing
- **PostgreSQL**: Metadata & session storage
- **MongoDB**: Event logs & forensic data
- **Redis**: Caching & session management
- **S3**: Evidence storage with encryption

### DevOps & Infrastructure
- Docker containerization with GPU support
- Kubernetes manifests for production scaling
- Prometheus + Grafana monitoring
- CI/CD pipeline with automated testing
- Load balancing & auto-scaling
- HTTPS + JWT security

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   React PWA     │    │  Node Signaling  │    │  FastAPI GPU    │
│                 │    │                 │    │  Microservices   │
│ • WebRTC Capture│◄──►│ • Socket.IO      │◄──►│ • AI Models      │
│ • ONNX Edge     │    │ • Device Pairing │    │ • TensorRT       │
│ • Real-time UI  │    │ • Room Mgmt      │    │ • GPU Workers    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │   Databases     │
                    │                 │
                    │ • PostgreSQL    │
                    │ • MongoDB       │
                    │ • Redis         │
                    │ • S3 Storage    │
                    └─────────────────┘
```

## 📋 Prerequisites

### System Requirements
- **OS**: Ubuntu 20.04+ / macOS 12+ / Windows 11
- **CPU**: Intel i5/AMD Ryzen 5 or better
- **RAM**: 16GB minimum, 32GB recommended
- **GPU**: NVIDIA RTX 30-series+ with 8GB VRAM (CUDA 11.8+)
- **Storage**: 50GB SSD for models and data

### Software Dependencies
- **Python**: 3.9+ with pip
- **Node.js**: 18+ with npm
- **Docker**: 24+ with Docker Compose
- **NVIDIA Drivers**: 520+ with CUDA 11.8+
- **FFmpeg**: 4.4+ for video processing

## 🛠️ Installation

### 1. Clone Repository
```bash
git clone https://github.com/your-org/advait-digital-trust-engine.git
cd advait-digital-trust-engine
```

### 2. Environment Setup

#### GPU Setup (Ubuntu)
```bash
# Install NVIDIA drivers
sudo apt update
sudo apt install nvidia-driver-520

# Install CUDA 11.8
wget https://developer.download.nvidia.com/compute/cuda/11.8.0/local_installers/cuda_11.8.0_520.61.05_linux.run
sudo sh cuda_11.8.0_520.61.05_linux.run

# Install cuDNN
wget https://developer.download.nvidia.com/compute/cudnn/8.9.2/local_installers/cudnn-linux-x86_64-8.9.2.26_cuda11-archive.tar.xz
tar -xvf cudnn-linux-x86_64-8.9.2.26_cuda11-archive.tar.xz
sudo cp cudnn-linux-x86_64-8.9.2.26_cuda11-archive/include/cudnn*.h /usr/local/cuda/include
sudo cp cudnn-linux-x86_64-8.9.2.26_cuda11-archive/lib/libcudnn* /usr/local/cuda/lib64
```

#### Python Environment
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r backend/fastapi/requirements.txt
```

#### Node.js Setup
```bash
# Install dependencies
npm install

# Backend signaling server
cd backend/nodejs
npm install
cd ../..
```

### 3. Docker Setup (Recommended)
```bash
# Build and start all services
docker-compose up --build

# Or run in background
docker-compose up -d --build
```

### 4. Manual Setup (Development)

#### Start FastAPI Backend
```bash
cd backend/fastapi
python main.py
# API available at http://localhost:8000
# Docs at http://localhost:8000/docs
```

#### Start Node.js Signaling Server
```bash
cd backend/nodejs
npm start
# Server available at http://localhost:3001
```

#### Start React Frontend
```bash
npm run dev
# App available at http://localhost:3000
```

## 🔧 Configuration

### Environment Variables

Create `.env` file in project root:

```bash
# FastAPI
CUDA_VISIBLE_DEVICES=0
MODEL_CACHE_DIR=./models
DATABASE_URL=postgresql://user:pass@localhost:5432/advait

# Node.js
NODE_ENV=development
PORT=3001
REDIS_URL=redis://localhost:6379

# React
REACT_APP_API_URL=http://localhost:8000
REACT_APP_SIGNALING_URL=http://localhost:3001
REACT_APP_S3_BUCKET=advait-evidence
```

### Model Configuration

Models are automatically downloaded on first run. For custom models:

```bash
# Download models to backend/fastapi/models/
mkdir -p backend/fastapi/models
# Place your ONNX/TensorRT models here
```

## 🚀 Usage

### Basic Usage

1. **Start the application**:
   ```bash
   docker-compose up
   ```

2. **Access the interface**:
   - Frontend: http://localhost:3000
   - API Docs: http://localhost:8000/docs
   - Health Check: http://localhost:3001/health

3. **Device Pairing**:
   - Click "Pair Device" to generate QR code
   - Scan with mobile device for dual-device verification

4. **Start Analysis**:
   - Allow camera/microphone permissions
   - Click "Start Recording"
   - View real-time integrity score

### API Usage

#### Analyze Video
```bash
curl -X POST "http://localhost:8000/analyze" \
  -F "video=@capture.webm" \
  -F "audio=@audio.wav"
```

Response:
```json
{
  "deepfake": 0.03,
  "spoof": 0.01,
  "rPPG": 0.95,
  "lipSync": 0.87,
  "microExp": 0.12,
  "gaze": 0.08,
  "multiPerson": 0.02,
  "audioSpoof": 0.05,
  "integrityScore": 92
}
```

#### WebRTC Signaling
```javascript
import io from 'socket.io-client';

const socket = io('http://localhost:3001');

// Join room
socket.emit('join_room', { roomId: 'session-123', deviceType: 'primary' });

// Handle offers/answers
socket.on('offer', (data) => {
  // Handle WebRTC offer
});
```

## 🧪 Testing

### Run Tests
```bash
# Backend tests
cd backend/fastapi
pytest

# Frontend tests
npm test

# Integration tests
docker-compose -f docker-compose.test.yml up
```

### Performance Benchmarking

```bash
# GPU performance test
cd backend/fastapi
python benchmark.py

# Expected results:
# - Deepfake detection: <200ms
# - rPPG analysis: <150ms
# - End-to-end pipeline: <500ms
```

## 📊 Monitoring

### Health Checks
- **FastAPI**: http://localhost:8000/health
- **Node.js**: http://localhost:3001/health
- **Docker**: `docker-compose ps`

### Metrics Dashboard
```bash
# Start monitoring stack
docker-compose -f docker-compose.monitoring.yml up
# Access Grafana at http://localhost:3002
```

### Logs
```bash
# View all logs
docker-compose logs -f

# Service-specific logs
docker-compose logs fastapi-backend
docker-compose logs signaling-server
```

## 🔒 Security

### Authentication
- JWT tokens for API access
- Device fingerprinting
- Session management with Redis

### Data Protection
- End-to-end encryption for video streams
- S3 server-side encryption for evidence
- GDPR-compliant data handling

### Network Security
- HTTPS with Let's Encrypt certificates
- WebRTC DTLS encryption
- CORS configuration

## 🚀 Deployment

### Production Setup

1. **Infrastructure**:
   ```bash
   # Kubernetes deployment
   kubectl apply -f k8s/

   # Or Docker Swarm
   docker stack deploy -c docker-compose.prod.yml advait
   ```

2. **SSL Certificates**:
   ```bash
   certbot --nginx -d your-domain.com
   ```

3. **Load Balancing**:
   ```nginx
   upstream advait_backend {
       server backend1:8000;
       server backend2:8000;
   }
   ```

### Scaling

```yaml
# Kubernetes HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: fastapi-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: fastapi-backend
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit changes: `git commit -m 'Add amazing feature'`
4. Push to branch: `git push origin feature/amazing-feature`
5. Open Pull Request

### Development Guidelines
- Use TypeScript for frontend code
- Follow PEP 8 for Python code
- Write tests for new features
- Update documentation
- Use conventional commits

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [PyTorch](https://pytorch.org/) for deep learning framework
- [ONNX Runtime](https://onnxruntime.ai/) for model optimization
- [WebRTC](https://webrtc.org/) for real-time communication
- [FastAPI](https://fastapi.tiangolo.com/) for API framework

## 📞 Support

- **Documentation**: [docs.advait-engine.com](https://docs.advait-engine.com)
- **Issues**: [GitHub Issues](https://github.com/your-org/advait-digital-trust-engine/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/advait-digital-trust-engine/discussions)

---

**ADVAIT Team** - Building the future of digital trust verification
