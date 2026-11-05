FROM nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    HF_HOME=/opt/huggingface \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

RUN apt-get update \
    && apt-get install --yes --no-install-recommends python3 python3-pip libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir --upgrade pip \
    && python3 -m pip install --no-cache-dir -r requirements.txt

COPY app.py voice_profile.pt ./

# Download model weights and its trusted remote implementation while network access
# is available at build time. Runtime runs in offline mode.
RUN HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 python3 -c \
    "from transformers import AutoModel, AutoProcessor; model_id='Edge0/Audio8-TTS-Realistic-0.6b'; AutoProcessor.from_pretrained(model_id, trust_remote_code=True); AutoModel.from_pretrained(model_id, trust_remote_code=True)"

EXPOSE 8000

CMD ["python3", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
