import React, { useRef, useEffect, useState, useCallback } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { AlertCircle, Camera, Mic, Square, Upload, Zap } from 'lucide-react';
import { io, Socket } from 'socket.io-client';

interface IntegrityResult {
  deepfake: number;
  spoof: number;
  rppg: number;
  lipSync: number;
  microExp: number;
  gaze: number;
  multiPerson: number;
  audioSpoof: number;
  integrityScore: number;
}

const WebRTCCapture: React.FC = () => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const socketRef = useRef<Socket | null>(null);

  const [isRecording, setIsRecording] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [recordedChunks, setRecordedChunks] = useState<Blob[]>([]);
  const [results, setResults] = useState<IntegrityResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pairingCode, setPairingCode] = useState<string | null>(null);
  const [isPaired, setIsPaired] = useState(false);

  // Initialize Socket.IO connection
  useEffect(() => {
    socketRef.current = io('http://localhost:3001', {
      transports: ['websocket', 'polling']
    });

    socketRef.current.on('paired', (data) => {
      setIsPaired(true);
      setPairingCode(null);
    });

    socketRef.current.on('pairing_failed', (data) => {
      setError('Device pairing failed');
    });

    return () => {
      socketRef.current?.disconnect();
    };
  }, []);

  // Initialize camera
  const initializeCamera = useCallback(async () => {
    try {
      const mediaStream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          facingMode: 'user'
        },
        audio: true
      });

      setStream(mediaStream);
      if (videoRef.current) {
        videoRef.current.srcObject = mediaStream;
      }
      setError(null);
    } catch (err) {
      setError('Failed to access camera/microphone');
      console.error('Camera access error:', err);
    }
  }, []);

  // Start recording
  const startRecording = useCallback(() => {
    if (!stream) return;

    const mediaRecorder = new MediaRecorder(stream, {
      mimeType: 'video/webm;codecs=vp9,opus'
    });

    mediaRecorderRef.current = mediaRecorder;
    const chunks: Blob[] = [];

    mediaRecorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        chunks.push(event.data);
      }
    };

    mediaRecorder.onstop = () => {
      setRecordedChunks(chunks);
    };

    mediaRecorder.start();
    setIsRecording(true);
    setError(null);
  }, [stream]);

  // Stop recording
  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  }, [isRecording]);

  // Analyze captured data
  const analyzeCapture = useCallback(async () => {
    if (recordedChunks.length === 0) return;

    setIsAnalyzing(true);
    setError(null);

    try {
      const videoBlob = new Blob(recordedChunks, { type: 'video/webm' });

      // Extract audio if available
      const audioBlob = await extractAudioFromVideo(videoBlob);

      // Create form data
      const formData = new FormData();
      formData.append('video', videoBlob, 'capture.webm');
      if (audioBlob) {
        formData.append('audio', audioBlob, 'audio.wav');
      }

      // Send to FastAPI backend
      const response = await fetch('http://localhost:8000/analyze', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        throw new Error(`Analysis failed: ${response.statusText}`);
      }

      const result: IntegrityResult = await response.json();
      setResults(result);

    } catch (err) {
      setError('Analysis failed. Please try again.');
      console.error('Analysis error:', err);
    } finally {
      setIsAnalyzing(false);
    }
  }, [recordedChunks]);

  // Extract audio from video blob
  const extractAudioFromVideo = async (videoBlob: Blob): Promise<Blob | null> => {
    return new Promise((resolve) => {
      const video = document.createElement('video');
      const audioContext = new AudioContext();
      const reader = new FileReader();

      reader.onload = () => {
        video.src = reader.result as string;
        video.onloadedmetadata = () => {
          // For demo purposes, return null (audio extraction would require more complex implementation)
          resolve(null);
        };
      };

      reader.readAsDataURL(videoBlob);
    });
  };

  // Generate pairing QR code
  const generatePairingCode = useCallback(async () => {
    try {
      const response = await fetch('http://localhost:3001/pair', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ deviceType: 'primary' })
      });

      const data = await response.json();
      setPairingCode(data.pairingCode);
    } catch (err) {
      setError('Failed to generate pairing code');
    }
  }, []);

  // Cleanup
  useEffect(() => {
    return () => {
      if (stream) {
        stream.getTracks().forEach(track => track.stop());
      }
    };
  }, [stream]);

  const getIntegrityColor = (score: number) => {
    if (score >= 80) return 'text-green-600';
    if (score >= 60) return 'text-yellow-600';
    return 'text-red-600';
  };

  const getIntegrityBadge = (score: number) => {
    if (score >= 80) return 'Trusted';
    if (score >= 60) return 'Caution';
    return 'Suspicious';
  };

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Camera className="w-5 h-5" />
            WebRTC Capture & Analysis
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Video Preview */}
          <div className="relative">
            <video
              ref={videoRef}
              autoPlay
              muted
              playsInline
              className="w-full h-64 bg-black rounded-lg"
            />
            <canvas
              ref={canvasRef}
              className="hidden"
            />
          </div>

          {/* Controls */}
          <div className="flex gap-2 flex-wrap">
            <Button
              onClick={initializeCamera}
              disabled={!!stream}
              variant="outline"
            >
              <Camera className="w-4 h-4 mr-2" />
              Initialize Camera
            </Button>

            <Button
              onClick={startRecording}
              disabled={!stream || isRecording}
              variant="default"
            >
              <Mic className="w-4 h-4 mr-2" />
              Start Recording
            </Button>

            <Button
              onClick={stopRecording}
              disabled={!isRecording}
              variant="destructive"
            >
              <Square className="w-4 h-4 mr-2" />
              Stop Recording
            </Button>

            <Button
              onClick={analyzeCapture}
              disabled={recordedChunks.length === 0 || isAnalyzing}
              variant="secondary"
            >
              <Upload className="w-4 h-4 mr-2" />
              {isAnalyzing ? 'Analyzing...' : 'Analyze'}
            </Button>

            <Button
              onClick={generatePairingCode}
              variant="outline"
            >
              Pair Device
            </Button>
          </div>

          {/* Pairing Code */}
          {pairingCode && (
            <div className="p-4 bg-blue-50 rounded-lg">
              <p className="text-sm text-blue-800">
                Pairing Code: <strong>{pairingCode}</strong>
              </p>
              <p className="text-xs text-blue-600 mt-1">
                Use this code to pair with your mobile device
              </p>
            </div>
          )}

          {/* Error Display */}
          {error && (
            <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
              <div className="flex items-center gap-2">
                <AlertCircle className="w-4 h-4 text-red-600" />
                <p className="text-sm text-red-800">{error}</p>
              </div>
            </div>
          )}

          {/* Analysis Progress */}
          {isAnalyzing && (
            <div className="space-y-2">
              <p className="text-sm text-gray-600">Analyzing capture...</p>
              <Progress value={undefined} className="w-full" />
            </div>
          )}

          {/* Results Display */}
          {results && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center justify-between">
                  Analysis Results
                  <Badge
                    variant={results.integrityScore >= 80 ? "default" : results.integrityScore >= 60 ? "secondary" : "destructive"}
                  >
                    {getIntegrityBadge(results.integrityScore)}
                  </Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="text-center">
                    <div className={`text-2xl font-bold ${getIntegrityColor(results.integrityScore)}`}>
                      {results.integrityScore}
                    </div>
                    <div className="text-sm text-gray-600">Integrity Score</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-blue-600">
                      {(results.deepfake * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Deepfake</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-green-600">
                      {(results.spoof * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Spoof</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-purple-600">
                      {(results.rppg * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">rPPG</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-orange-600">
                      {(results.lipSync * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Lip Sync</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-red-600">
                      {(results.microExp * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Micro Exp</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-indigo-600">
                      {(results.gaze * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Gaze</div>
                  </div>

                  <div className="text-center">
                    <div className="text-2xl font-bold text-teal-600">
                      {(results.multiPerson * 100).toFixed(1)}%
                    </div>
                    <div className="text-sm text-gray-600">Multi Person</div>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default WebRTCCapture;
