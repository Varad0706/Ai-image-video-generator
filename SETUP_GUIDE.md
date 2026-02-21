# 🚀 AI Image & Video Generator - Setup Guide
## Optimized for RTX 3050 + 16GB RAM

---

## 📋 Prerequisites

Before starting, ensure you have:
- ✅ Windows 10/11
- ✅ NVIDIA RTX 3050 graphics card
- ✅ 16GB RAM
- ✅ 20GB free disk space
- ✅ Internet connection

---

## 🔧 Step-by-Step Installation

### Step 1: Install Python 3.10

1. Download Python 3.10.11 from: https://www.python.org/downloads/release/python-31011/
2. Run installer and **CHECK** "Add Python to PATH"
3. Click "Install Now"
4. Verify installation:
   ```bash
   python --version
   ```
   Should show: `Python 3.10.11`

### Step 2: Install CUDA Toolkit

Your RTX 3050 needs CUDA drivers:

1. Download CUDA 11.8 from: https://developer.nvidia.com/cuda-11-8-0-download-archive
2. Select: Windows → x86_64 → 11 → exe (local)
3. Run installer (takes 10-15 minutes)
4. Restart your computer

### Step 3: Update GPU Drivers

1. Visit: https://www.nvidia.com/download/index.aspx
2. Select: RTX 3050 → Windows → Search
3. Download and install latest driver
4. Restart computer

### Step 4: Install PyTorch with CUDA

Open Command Prompt (cmd) as Administrator and run:

```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

This installs PyTorch with CUDA 11.8 support (about 2-3GB download).

### Step 5: Install Application Dependencies

Navigate to the project folder:

```bash
cd path\to\ai_generator
```

Install all requirements:

```bash
pip install -r requirements.txt
```

This will take 10-15 minutes and download about 5-8GB of data.

### Step 6: Install xformers (Optional but Recommended)

For faster generation, install xformers:

```bash
pip install xformers
```

If this fails, skip it - the app will work without it.

### Step 7: First Run & Model Download

Run the application:

```bash
python app.py
```

**First time only:** This will download Stable Diffusion model (about 4GB)
- Takes 10-20 minutes depending on internet speed
- Models are cached, so subsequent runs are instant

Once you see "Launching web interface...", you're ready!

---

## 🎨 Using the Application

### Basic Usage

1. **Open your browser** to: `http://localhost:7860`
2. **Generate an image:**
   - Go to "Text-to-Image" tab
   - Enter prompt: "a beautiful sunset over mountains, highly detailed"
   - Click "Generate Image"
   - Wait 15-30 seconds

3. **Settings for RTX 3050:**
   - Resolution: 512x512 (fastest)
   - Steps: 25 (good balance)
   - Guidance: 7.5

### For Video Generation

You have two options:

#### Option A: Replicate API (Fast, Limited Free)

1. Sign up at: https://replicate.com
2. Get free $5 credit (about 50 videos)
3. Go to: Account Settings → API Tokens
4. Copy your token

**Set environment variable:**

Windows Command Prompt:
```bash
setx REPLICATE_API_TOKEN "your_token_here"
```

PowerShell:
```bash
$env:REPLICATE_API_TOKEN="your_token_here"
```

5. Restart the application

#### Option B: Hugging Face (Slower but Free)

1. Use the app to generate images
2. Click the Hugging Face links provided
3. Upload your image there (no signup required)
4. Generate videos for free (may have queue)

---

## ⚡ Performance Tips

### For Faster Generation:
- Use 512x512 resolution
- Reduce steps to 20
- Close other GPU-intensive apps
- Don't run games while generating

### For Better Quality:
- Use 768x768 resolution (slower)
- Increase steps to 30-40
- Use detailed prompts
- Add negative prompts

### For 4K Upscaling:
Images are generated at 512-768px. To upscale:

**Online Tools (Free):**
- https://www.upscale.media
- https://bigjpg.com
- https://waifu2x.udp.jp

**Local Tools:**
```bash
pip install realesrgan
```

---

## 🐛 Troubleshooting

### "CUDA out of memory" error
- ✅ Reduce resolution to 512x512
- ✅ Reduce steps to 20
- ✅ Close other applications
- ✅ Restart computer

### "No module named 'torch'"
```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118
```

### Model download fails
- Check internet connection
- Disable VPN
- Try again later
- Check disk space (need 20GB free)

### Application won't start
1. Check Python version: `python --version` (should be 3.10)
2. Reinstall dependencies: `pip install -r requirements.txt --force-reinstall`
3. Check CUDA: `python -c "import torch; print(torch.cuda.is_available())"`

### Gradio won't open in browser
- Manually open: http://localhost:7860
- Try: http://127.0.0.1:7860
- Check firewall settings

---

## 📁 Project Structure

```
ai_generator/
├── app.py              # Main application
├── requirements.txt    # Dependencies
├── SETUP_GUIDE.md     # This file
├── outputs/           # Generated images/videos (created automatically)
└── models/            # Cached models (created automatically)
```

---

## 🎯 Example Prompts

### For Images:

**Realistic:**
```
a professional photo of a mountain landscape at sunset, golden hour, 
highly detailed, 4k, dramatic lighting, national geographic style
```

**Artistic:**
```
an oil painting of a cat sitting on a windowsill, impressionist style, 
vibrant colors, soft lighting, masterpiece
```

**Animated:**
```
anime style character, detailed eyes, colorful hair, fantasy background,
studio ghibli style, high quality
```

**Negative Prompts (use these):**
```
ugly, blurry, low quality, distorted, watermark, text, bad anatomy,
disfigured, worst quality
```

### For Videos:

```
a cat walking on the beach, ocean waves in background, sunny day, realistic
```

```
time-lapse of clouds moving over mountains, sunset, dramatic lighting
```

```
zoom in slowly on a flower blooming, macro shot, nature documentary style
```

---

## 🆘 Getting Help

If you encounter issues:

1. Check this guide's Troubleshooting section
2. Search error message online
3. Check GPU drivers are updated
4. Ensure 20GB+ free disk space
5. Restart computer and try again

---

## 📊 System Requirements Summary

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| GPU | RTX 3050 | RTX 3060+ |
| RAM | 16GB | 32GB |
| Storage | 20GB | 50GB SSD |
| Python | 3.10 | 3.10 |
| CUDA | 11.8 | 11.8+ |

---

## 🎉 You're All Set!

Run `python app.py` and start creating!

**First generation will be slow** as models load into GPU memory.
Subsequent generations will be much faster (15-30 seconds per image).

Enjoy creating! 🚀
