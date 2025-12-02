from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import asyncio
import logging
import sys
import os
import torch
import numpy as np

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from services.deepfake_detector import DeepfakeDetector
    from services.spoof_detector import SpoofDetector
    from services.rppg_engine import RPPGEngine
    from services.lip_sync_engine import LipSyncEngine
    from services.micro_expression_analyzer import MicroExpressionAnalyzer
    from services.gaze_engine import GazeEngine
    from services.room_guardian import RoomGuardian
    from services.audio_spoof_detector import AudioSpoofDetector
    from services.fusion_transformer import IntegrityFusionTransformer
except ImportError:
    # Fallback for package-style imports
    from .services.deepfake_detector import DeepfakeDetector
    from .services.spoof_detector import SpoofDetector
    from .services.rppg_engine import RPPGEngine
    from .services.lip_sync_engine import LipSyncEngine
    from .services.micro_expression_analyzer import MicroExpressionAnalyzer
    from .services.gaze_engine import GazeEngine
    from .services.room_guardian import RoomGuardian
    from .services.audio_spoof_detector import AudioSpoofDetector
    from .services.fusion_transformer import IntegrityFusionTransformer

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="ADVAIT Digital Trust Engine", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize GPU services
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
logger.info(f"Using device: {device}")

# Initialize all engines
deepfake_detector = DeepfakeDetector(device)
spoof_detector = SpoofDetector(device)
rppg_engine = RPPGEngine(device)
lip_sync_engine = LipSyncEngine(device)
micro_expression = MicroExpressionAnalyzer(device)
gaze_engine = GazeEngine(device)
room_guardian = RoomGuardian(device)
audio_spoof_detector = AudioSpoofDetector(device)
fusion_transformer = IntegrityFusionTransformer(device)

class IntegrityResult(BaseModel):
    deepfake: float
    spoof: float
    rppg: float
    lipSync: float
    microExp: float
    gaze: float
    multiPerson: float
    roomAudioSpoof: float
    audioSpoof: float
    integrityScore: int

@app.get("/")
async def root():
    return {"message": "ADVAIT Digital Trust Engine API"}

@app.post("/analyze", response_model=IntegrityResult)
async def analyze_integrity(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    audio: Optional[UploadFile] = File(None),
    room_scan: Optional[UploadFile] = File(None)
):
    """
    Main analysis endpoint for integrity scoring
    """
    try:
        # Read video data
        video_data = await video.read()
        audio_data = await audio.read() if audio else None
        room_data = await room_scan.read() if room_scan else None

        # Run all analyses in parallel
        async def dummy_audio_analysis():
            return 0.0

        tasks = [
            deepfake_detector.analyze(video_data),
            spoof_detector.analyze(video_data),
            rppg_engine.analyze(video_data),
            lip_sync_engine.analyze(video_data, audio_data),
            micro_expression.analyze(video_data),
            gaze_engine.analyze(video_data),
            room_guardian.analyze(room_data or video_data),
            audio_spoof_detector.analyze(audio_data) if audio_data else dummy_audio_analysis(),
        ]

        results = await asyncio.gather(*tasks)

        # Extract scores
        deepfake_score = results[0]
        spoof_score = results[1]
        rppg_score = results[2]
        lip_sync_score = results[3]
        micro_exp_score = results[4]
        gaze_score = results[5]
        multi_person_score, room_audio_spoof_score = results[6]
        audio_spoof_score = results[7] if audio_data else 0.0

        # Fuse scores (await async function)
        integrity_score = await fusion_transformer.fuse_scores({
            'deepfake': deepfake_score,
            'spoof': spoof_score,
            'rppg': rppg_score,
            'lip_sync': lip_sync_score,
            'micro_exp': micro_exp_score,
            'gaze': gaze_score,
            'multi_person': multi_person_score,
            'room_audio_spoof': room_audio_spoof_score,
            'audio_spoof': audio_spoof_score
        })

        return IntegrityResult(
            deepfake=deepfake_score,
            spoof=spoof_score,
            rppg=rppg_score,
            lipSync=lip_sync_score,
            microExp=micro_exp_score,
            gaze=gaze_score,
            multiPerson=multi_person_score,
            roomAudioSpoof=room_audio_spoof_score,
            audioSpoof=audio_spoof_score,
            integrityScore=int(integrity_score)
        )

    except Exception as e:
        logger.error(f"Analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.get("/health")
async def health_check():
    return {"status": "healthy", "gpu_available": torch.cuda.is_available()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
