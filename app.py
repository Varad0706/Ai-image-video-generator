"""
AI Image & Video Generator with Upscaling
Optimized for RTX 3050 with hybrid local/cloud processing
"""

import gradio as gr
import torch
from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
from PIL import Image
import requests
import os
import json
from io import BytesIO
import base64
import numpy as np
import cv2

# Configuration
REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN", "")
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# Global variables for models
sd_pipe = None
upscaler = None

# Check if RealESRGAN is available
try:
    from basicsr.archs.rrdbnet_arch import RRDBNet
    from realesrgan import RealESRGANer
    REALESRGAN_AVAILABLE = True
except ImportError:
    REALESRGAN_AVAILABLE = False
    print("⚠️  RealESRGAN not installed. Upscaling will use basic interpolation.")

def initialize_models():
    """Initialize Stable Diffusion model optimized for RTX 3050"""
    global sd_pipe
    
    print("🚀 Initializing Stable Diffusion for RTX 3050...")
    
    try:
        # Using SD 1.5 for better performance on RTX 3050
        model_id = "runwayml/stable-diffusion-v1-5"
        
        sd_pipe = StableDiffusionPipeline.from_pretrained(
            model_id,
            torch_dtype=torch.float16,  # Use half precision for memory efficiency
            safety_checker=None,  # Disable to save VRAM
        )
        
        # Optimize for RTX 3050 (limited VRAM)
        sd_pipe = sd_pipe.to(DEVICE)
        sd_pipe.scheduler = DPMSolverMultistepScheduler.from_config(sd_pipe.scheduler.config)
        sd_pipe.enable_attention_slicing()  # Reduces VRAM usage
        
        # Optional: Enable xformers if available for faster generation
        try:
            sd_pipe.enable_xformers_memory_efficient_attention()
            print("✅ xformers enabled for faster generation")
        except:
            print("⚠️  xformers not available, using standard attention")
        
        print("✅ Stable Diffusion loaded successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        return False

def initialize_upscaler():
    """Initialize RealESRGAN upscaler if available"""
    global upscaler
    
    if not REALESRGAN_AVAILABLE:
        print("⚠️  RealESRGAN not available, will use basic upscaling")
        return False
    
    try:
        print("🎨 Initializing RealESRGAN upscaler...")
        
        # Use RealESRGAN_x4plus model (best quality)
        model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
        
        upscaler = RealESRGANer(
            scale=4,
            model_path='https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth',
            model=model,
            tile=0,  # No tiling for better quality
            tile_pad=10,
            pre_pad=0,
            half=True if DEVICE == "cuda" else False,  # Use FP16 on GPU
            device=DEVICE
        )
        
        print("✅ RealESRGAN upscaler loaded!")
        return True
        
    except Exception as e:
        print(f"⚠️  Could not load RealESRGAN: {e}")
        print("   Will use basic upscaling instead")
        return False

def upscale_image(image, scale=2, use_ai=True):
    """Upscale image using RealESRGAN or basic interpolation"""
    
    if image is None:
        return None, "❌ No image provided"
    
    try:
        # Convert PIL to numpy array
        if isinstance(image, Image.Image):
            img_array = np.array(image)
        else:
            img_array = image
        
        # AI Upscaling with RealESRGAN
        if use_ai and REALESRGAN_AVAILABLE and upscaler is not None:
            print(f"🎨 AI Upscaling {scale}×...")
            
            # RealESRGAN handles 4× natively
            if scale == 4:
                output, _ = upscaler.enhance(img_array, outscale=4)
            elif scale == 2:
                output, _ = upscaler.enhance(img_array, outscale=2)
            else:
                # For other scales, do 4× then resize
                output, _ = upscaler.enhance(img_array, outscale=4)
                new_h = int(output.shape[0] * scale / 4)
                new_w = int(output.shape[1] * scale / 4)
                output = cv2.resize(output, (new_w, new_h), interpolation=cv2.INTER_LANCZOS4)
            
            result = Image.fromarray(output)
            info = f"✅ AI Upscaled {scale}×!\nOriginal: {img_array.shape[1]}×{img_array.shape[0]}\nUpscaled: {result.size[0]}×{result.size[1]}"
            
        # Basic Upscaling (fallback)
        else:
            print(f"🔧 Basic upscaling {scale}×...")
            
            if isinstance(image, np.ndarray):
                image = Image.fromarray(image)
            
            new_size = (image.size[0] * scale, image.size[1] * scale)
            result = image.resize(new_size, Image.LANCZOS)
            
            info = f"✅ Upscaled {scale}× (Basic)\nOriginal: {image.size[0]}×{image.size[1]}\nUpscaled: {result.size[0]}×{result.size[1]}"
            
            if not REALESRGAN_AVAILABLE:
                info += "\n\n💡 Install RealESRGAN for AI upscaling:\npip install realesrgan"
        
        # Save upscaled image
        output_path = f"/home/claude/ai_generator/outputs/upscaled_{scale}x_{hash(str(image))}.png"
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        result.save(output_path)
        
        return result, info
        
    except torch.cuda.OutOfMemoryError:
        return None, "❌ Out of memory! Try closing other apps or use 2× instead of 4×."
    except Exception as e:
        return None, f"❌ Upscaling error: {str(e)}"

def generate_image(prompt, negative_prompt, num_steps, guidance_scale, width, height, seed):
    """Generate image using local Stable Diffusion"""
    
    if sd_pipe is None:
        return None, "⚠️ Model not loaded. Please restart the application."
    
    try:
        # Validate dimensions for RTX 3050
        if width > 768 or height > 768:
            return None, "⚠️ For RTX 3050, max resolution is 768x768. Higher resolutions may cause out-of-memory errors."
        
        # Set seed for reproducibility
        generator = torch.Generator(device=DEVICE)
        if seed != -1:
            generator = generator.manual_seed(seed)
        
        # Generate image
        with torch.inference_mode():
            result = sd_pipe(
                prompt=prompt,
                negative_prompt=negative_prompt,
                num_inference_steps=num_steps,
                guidance_scale=guidance_scale,
                width=width,
                height=height,
                generator=generator
            )
        
        image = result.images[0]
        
        # Save image
        output_path = f"/home/claude/ai_generator/outputs/image_{hash(prompt)}.png"
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        image.save(output_path)
        
        info = f"✅ Image generated successfully!\nResolution: {width}x{height}\nSteps: {num_steps}\nGuidance: {guidance_scale}"
        
        return image, info
        
    except torch.cuda.OutOfMemoryError:
        return None, "❌ Out of memory! Try reducing resolution to 512x512 or lower steps."
    except Exception as e:
        return None, f"❌ Error: {str(e)}"

def generate_video_replicate(prompt, image, duration):
    """Generate video using Replicate API (free tier)"""
    
    if not REPLICATE_API_TOKEN:
        return None, "⚠️ Please set REPLICATE_API_TOKEN environment variable. Get free credits at replicate.com"
    
    try:
        # Prepare API request
        api_url = "https://api.replicate.com/v1/predictions"
        headers = {
            "Authorization": f"Token {REPLICATE_API_TOKEN}",
            "Content-Type": "application/json"
        }
        
        # Convert image to base64 if provided
        input_data = {"prompt": prompt}
        if image is not None:
            buffered = BytesIO()
            image.save(buffered, format="PNG")
            img_str = base64.b64encode(buffered.getvalue()).decode()
            input_data["image"] = f"data:image/png;base64,{img_str}"
        
        # Using Zeroscope v2 XL for text-to-video (free tier available)
        data = {
            "version": "9f747673945c62801b13b84701c783929c0ee784e4748ec062204894dda1a351",
            "input": input_data
        }
        
        response = requests.post(api_url, headers=headers, json=data)
        prediction = response.json()
        
        if response.status_code != 201:
            return None, f"❌ API Error: {prediction.get('detail', 'Unknown error')}"
        
        # Poll for results
        prediction_url = prediction['urls']['get']
        
        info = "🎬 Video generation started...\n"
        info += f"Prediction ID: {prediction['id']}\n"
        info += "⏳ This may take 2-5 minutes. Check status at:\n"
        info += prediction_url
        
        return None, info
        
    except Exception as e:
        return None, f"❌ Error: {str(e)}"

def generate_video_hf(prompt, image):
    """Generate video using Hugging Face Spaces (free but slower)"""
    
    info = "🎬 Hugging Face video generation:\n\n"
    info += "Free options:\n"
    info += "1. Visit: https://huggingface.co/spaces/damo-vilab/modelscope-text-to-video-synthesis\n"
    info += "2. Or: https://huggingface.co/spaces/Ali-Vilab/i2vgen-xl\n\n"
    info += "⚠️ These are free but may have queues. Upload your generated image there."
    
    return None, info

def upscale_video_api(video_path, scale=2):
    """Upscale video using Replicate API"""
    
    if not REPLICATE_API_TOKEN:
        info = "⚠️ Please set REPLICATE_API_TOKEN environment variable.\n\n"
        info += "Get free credits at: https://replicate.com\n\n"
        info += "🌐 Alternative free options:\n"
        info += "1. CapCut: https://www.capcut.com (free desktop app)\n"
        info += "2. Runway ML: https://runwayml.com (free tier)\n"
        info += "3. VEED.io: https://www.veed.io (free online)\n\n"
        info += "📥 Download your video and upload to any of these services for free upscaling!"
        return None, info
    
    if video_path is None:
        return None, "❌ No video provided"
    
    try:
        # Prepare API request
        api_url = "https://api.replicate.com/v1/predictions"
        headers = {
            "Authorization": f"Token {REPLICATE_API_TOKEN}",
            "Content-Type": "application/json"
        }
        
        # Read video file and convert to base64
        with open(video_path, 'rb') as video_file:
            video_bytes = video_file.read()
            video_b64 = base64.b64encode(video_bytes).decode()
        
        # Using video upscaling model
        # Note: This is a placeholder - actual model ID may vary
        data = {
            "version": "video-upscaler-model-id",  # Replace with actual model
            "input": {
                "video": f"data:video/mp4;base64,{video_b64}",
                "scale": scale
            }
        }
        
        response = requests.post(api_url, headers=headers, json=data)
        prediction = response.json()
        
        if response.status_code != 201:
            return None, f"❌ API Error: {prediction.get('detail', 'Unknown error')}"
        
        # Poll for results
        prediction_url = prediction['urls']['get']
        
        info = "🎬 Video upscaling started...\n"
        info += f"Prediction ID: {prediction['id']}\n"
        info += f"Upscaling: {scale}×\n"
        info += "⏳ This may take 5-15 minutes. Check status at:\n"
        info += prediction_url + "\n\n"
        info += "💡 The upscaled video will be available at the URL above when ready."
        
        return None, info
        
    except Exception as e:
        return None, f"❌ Error: {str(e)}"

def upscale_video_instructions():
    """Provide instructions for video upscaling services"""
    
    info = "🎬 **FREE Video Upscaling Services**\n\n"
    
    info += "### 🌟 Recommended Options:\n\n"
    
    info += "**1. CapCut (Best Free Option)**\n"
    info += "   - URL: https://www.capcut.com\n"
    info += "   - 100% Free desktop app\n"
    info += "   - AI video enhancement\n"
    info += "   - Easy to use\n"
    info += "   - Upscale to 4K\n\n"
    
    info += "**2. Runway ML**\n"
    info += "   - URL: https://runwayml.com\n"
    info += "   - Free tier available\n"
    info += "   - Professional quality\n"
    info += "   - AI-powered upscaling\n"
    info += "   - Fast processing\n\n"
    
    info += "**3. VEED.io**\n"
    info += "   - URL: https://www.veed.io\n"
    info += "   - Free online tool\n"
    info += "   - No download needed\n"
    info += "   - Quick and simple\n\n"
    
    info += "**4. HitPaw (Trial)**\n"
    info += "   - Free trial available\n"
    info += "   - Desktop app\n"
    info += "   - Batch processing\n\n"
    
    info += "### 📝 How to Use:\n\n"
    info += "1. Generate/download your video\n"
    info += "2. Visit one of the services above\n"
    info += "3. Upload your video\n"
    info += "4. Select upscale quality (1080p, 4K, etc.)\n"
    info += "5. Process (5-15 minutes)\n"
    info += "6. Download upscaled video\n\n"
    
    info += "### ✅ Why Use These Services:\n\n"
    info += "- ⚡ Fast processing (cloud servers)\n"
    info += "- 😊 No laptop stress\n"
    info += "- 🎨 Professional quality\n"
    info += "- 💰 Free or very affordable\n"
    info += "- 🚀 Much faster than local processing\n\n"
    
    info += "### 🔑 For Replicate API:\n\n"
    info += "1. Sign up at https://replicate.com\n"
    info += "2. Get API token from account settings\n"
    info += "3. Set: export REPLICATE_API_TOKEN=your_token\n"
    info += "4. Restart this app\n"
    
    return info

# Create Gradio Interface
def create_interface():
    """Create the web interface"""
    
    with gr.Blocks(
        title="AI Image & Video Generator",
        theme=gr.themes.Base(
            primary_hue="blue",
            secondary_hue="purple",
        ),
        css="""
            #main-header {
                text-align: center;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                padding: 2rem;
                border-radius: 1rem;
                margin-bottom: 2rem;
                color: white;
            }
            #main-header h1 {
                font-size: 3rem;
                font-weight: 800;
                margin: 0;
                background: linear-gradient(to right, #fff, #a8d8ff);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            #main-header p {
                font-size: 1.2rem;
                margin: 0.5rem 0 0 0;
                opacity: 0.9;
            }
            .feature-badge {
                display: inline-block;
                padding: 0.3rem 0.8rem;
                background: rgba(255,255,255,0.2);
                border-radius: 1rem;
                margin: 0.2rem;
                font-size: 0.9rem;
            }
        """
    ) as demo:
        
        # Header
        with gr.Row():
            with gr.Column():
                gr.HTML("""
                    <div id="main-header">
                        <h1>🎨 AI Generation Studio</h1>
                        <p>Powered by RTX 3050 + Cloud APIs</p>
                        <div style="margin-top: 1rem;">
                            <span class="feature-badge">✨ Text-to-Image</span>
                            <span class="feature-badge">🎬 Text-to-Video</span>
                            <span class="feature-badge">🖼️ Image-to-Video</span>
                            <span class="feature-badge">⚡ Local + Cloud</span>
                        </div>
                    </div>
                """)
        
        # Image Generation Section
        with gr.Tab("🎨 Text-to-Image (Local GPU)"):
            gr.Markdown("""
            ### Generate Images Locally on Your RTX 3050
            Unlimited free generations! Optimized for your hardware.
            """)
            
            with gr.Row():
                with gr.Column():
                    img_prompt = gr.Textbox(
                        label="Prompt",
                        placeholder="a beautiful landscape with mountains and lake, sunset, highly detailed, 4k",
                        lines=3
                    )
                    img_negative = gr.Textbox(
                        label="Negative Prompt",
                        placeholder="ugly, blurry, low quality, distorted",
                        lines=2
                    )
                    
                    with gr.Row():
                        img_width = gr.Slider(256, 768, 512, step=64, label="Width")
                        img_height = gr.Slider(256, 768, 512, step=64, label="Height")
                    
                    with gr.Row():
                        img_steps = gr.Slider(10, 50, 25, step=5, label="Steps (higher = better quality)")
                        img_guidance = gr.Slider(1, 20, 7.5, step=0.5, label="Guidance Scale")
                    
                    img_seed = gr.Number(label="Seed (-1 for random)", value=-1)
                    
                    img_generate_btn = gr.Button("🎨 Generate Image", variant="primary", size="lg")
                
                with gr.Column():
                    img_output = gr.Image(label="Generated Image", type="pil")
                    img_info = gr.Textbox(label="Generation Info", lines=4)
            
            img_generate_btn.click(
                fn=generate_image,
                inputs=[img_prompt, img_negative, img_steps, img_guidance, img_width, img_height, img_seed],
                outputs=[img_output, img_info]
            )
            
            gr.Markdown("""
            **💡 Tips for RTX 3050:**
            - Keep resolution at 512x512 for fastest results
            - 768x768 works but may be slower
            - Use 20-30 steps for good quality
            - Guidance scale 7-10 works best for most prompts
            """)
        
        # Video Generation Section
        with gr.Tab("🎬 Text-to-Video (Cloud API)"):
            gr.Markdown("""
            ### Generate Videos with Cloud APIs
            Uses Replicate free tier (~50 videos/month) or Hugging Face Spaces (unlimited but slower)
            """)
            
            with gr.Row():
                with gr.Column():
                    vid_method = gr.Radio(
                        ["Replicate API (Fast)", "Hugging Face (Free & Slow)"],
                        label="Generation Method",
                        value="Replicate API (Fast)"
                    )
                    vid_prompt = gr.Textbox(
                        label="Video Prompt",
                        placeholder="a cat walking on the beach, ocean waves, sunny day",
                        lines=3
                    )
                    vid_duration = gr.Slider(2, 5, 3, step=1, label="Duration (seconds)")
                    
                    vid_generate_btn = gr.Button("🎬 Generate Video", variant="primary", size="lg")
                
                with gr.Column():
                    vid_output = gr.Video(label="Generated Video")
                    vid_info = gr.Textbox(label="Status", lines=6)
            
            def route_video_generation(method, prompt, duration):
                if "Replicate" in method:
                    return generate_video_replicate(prompt, None, duration)
                else:
                    return generate_video_hf(prompt, None)
            
            vid_generate_btn.click(
                fn=route_video_generation,
                inputs=[vid_method, vid_prompt, vid_duration],
                outputs=[vid_output, vid_info]
            )
            
            gr.Markdown("""
            **🔑 Setup Replicate API:**
            1. Sign up at [replicate.com](https://replicate.com) (free $5 credit)
            2. Get your API token from account settings
            3. Set environment variable: `export REPLICATE_API_TOKEN=your_token`
            4. Restart the application
            
            **Or use Hugging Face Spaces for completely free generation!**
            """)
        
        # Image-to-Video Section
        with gr.Tab("🖼️ Image-to-Video (Cloud API)"):
            gr.Markdown("""
            ### Animate Your Generated Images
            Turn static images into short video clips
            """)
            
            with gr.Row():
                with gr.Column():
                    i2v_image = gr.Image(label="Input Image", type="pil")
                    i2v_prompt = gr.Textbox(
                        label="Animation Prompt",
                        placeholder="camera zoom in, slow motion",
                        lines=2
                    )
                    i2v_generate_btn = gr.Button("🎬 Animate Image", variant="primary", size="lg")
                
                with gr.Column():
                    i2v_output = gr.Video(label="Animated Video")
                    i2v_info = gr.Textbox(label="Status", lines=6)
            
            i2v_generate_btn.click(
                fn=lambda img, prompt: generate_video_replicate(prompt, img, 3),
                inputs=[i2v_image, i2v_prompt],
                outputs=[i2v_output, i2v_info]
            )
        
        # Upscaling Section
        with gr.Tab("⬆️ Upscale Images"):
            gr.Markdown("""
            ### Upscale Your Images to 4K
            Turn 512×512 images into 2048×2048 or higher!
            """)
            
            upscale_status = gr.Markdown(
                f"**Upscaling Engine:** {'✅ AI-Powered (RealESRGAN)' if REALESRGAN_AVAILABLE else '⚠️ Basic (Install RealESRGAN for better quality)'}"
            )
            
            with gr.Row():
                with gr.Column():
                    upscale_input = gr.Image(label="Image to Upscale", type="pil")
                    
                    with gr.Row():
                        upscale_2x_btn = gr.Button("⬆️ Upscale 2× (1024×1024)", variant="secondary", size="lg")
                        upscale_4x_btn = gr.Button("⬆️ Upscale 4× (2048×2048)", variant="primary", size="lg")
                    
                    upscale_info = gr.Textbox(label="Upscaling Info", lines=4)
                
                with gr.Column():
                    upscale_output = gr.Image(label="Upscaled Image", type="pil")
            
            upscale_2x_btn.click(
                fn=lambda img: upscale_image(img, scale=2, use_ai=True),
                inputs=[upscale_input],
                outputs=[upscale_output, upscale_info]
            )
            
            upscale_4x_btn.click(
                fn=lambda img: upscale_image(img, scale=4, use_ai=True),
                inputs=[upscale_input],
                outputs=[upscale_output, upscale_info]
            )
            
            gr.Markdown("""
            **💡 Tips:**
            - 2× upscaling: Faster, good for social media (512×512 → 1024×1024)
            - 4× upscaling: Slower, best for printing (512×512 → 2048×2048 = 4K!)
            - AI upscaling (RealESRGAN) gives much better quality than basic
            - Takes 5-15 seconds per image on RTX 3050A
            
            **📥 To upscale:**
            1. Generate image in "Text-to-Image" tab
            2. Right-click on image → Save
            3. Upload it here
            4. Click upscale button!
            
            **🔧 Install AI Upscaling:**
            ```
            pip install realesrgan
            ```
            Then restart the app for best quality!
            """)
        
        # Video Upscaling Section
        with gr.Tab("⬆️ Upscale Videos (Cloud)"):
            gr.Markdown("""
            ### Upscale Videos Using Cloud Services
            Fast, professional quality, no laptop stress!
            """)
            
            with gr.Row():
                with gr.Column():
                    gr.Markdown("""
                    #### 🎬 Best Free Video Upscaling Services
                    
                    Your videos stay on your device until you choose to upload them.
                    These services process videos on their servers (no laptop stress!).
                    """)
                    
                    video_upscale_service = gr.Radio(
                        [
                            "CapCut (Free Desktop App)",
                            "Runway ML (Free Tier)",
                            "VEED.io (Free Online)",
                            "Show All Options"
                        ],
                        label="Choose Service",
                        value="CapCut (Free Desktop App)"
                    )
                    
                    video_upscale_info_btn = gr.Button("📖 Show Instructions", variant="primary", size="lg")
                
                with gr.Column():
                    video_upscale_instructions = gr.Markdown("")
            
            def show_video_instructions(service):
                if "CapCut" in service:
                    return """
                    ### 🎨 CapCut - Best Free Option
                    
                    **Why CapCut?**
                    - ✅ 100% Free
                    - ✅ Desktop app (Windows/Mac)
                    - ✅ AI video enhancement
                    - ✅ Easy to use
                    - ✅ Upscale to 4K
                    - ✅ No watermarks
                    
                    **Steps:**
                    1. Download CapCut: https://www.capcut.com
                    2. Install and open CapCut
                    3. Click "Import" → Select your video
                    4. Click "Enhance" or "AI Enhancement"
                    5. Select "Upscale to 4K" or "1080p"
                    6. Click "Export"
                    7. Choose quality and export location
                    8. Done in 5-10 minutes!
                    
                    **Performance:**
                    - 10-sec video: ~3-5 minutes
                    - 30-sec video: ~10-15 minutes
                    - Your laptop: Just running the app UI (minimal stress) 😊
                    """
                
                elif "Runway" in service:
                    return """
                    ### 🚀 Runway ML - Professional Quality
                    
                    **Why Runway ML?**
                    - ✅ Free tier available
                    - ✅ Professional quality
                    - ✅ AI-powered upscaling
                    - ✅ Fast cloud processing
                    - ✅ Web-based (no download)
                    
                    **Steps:**
                    1. Visit: https://runwayml.com
                    2. Sign up for free account
                    3. Create new project
                    4. Upload your video
                    5. Select "Video Enhancement" or "Upscaling"
                    6. Choose target resolution
                    7. Process (3-10 minutes)
                    8. Download result
                    
                    **Free Tier:**
                    - Credits included
                    - Good for several videos
                    - Professional results
                    """
                
                elif "VEED" in service:
                    return """
                    ### 🌐 VEED.io - Quick Online Tool
                    
                    **Why VEED.io?**
                    - ✅ Free tier available
                    - ✅ 100% online (no download)
                    - ✅ Quick and simple
                    - ✅ AI enhancement
                    
                    **Steps:**
                    1. Visit: https://www.veed.io
                    2. Click "Video Enhancer" or "Upscaler"
                    3. Upload your video
                    4. Select quality/resolution
                    5. Click "Enhance" or "Process"
                    6. Wait 5-15 minutes
                    7. Download upscaled video
                    
                    **Free Tier:**
                    - Limited monthly videos
                    - Good quality
                    - Easy to use
                    """
                
                else:  # Show All Options
                    return upscale_video_instructions()
            
            video_upscale_info_btn.click(
                fn=show_video_instructions,
                inputs=[video_upscale_service],
                outputs=[video_upscale_instructions]
            )
            
            # Auto-show instructions on tab load
            video_upscale_instructions.value = show_video_instructions("CapCut (Free Desktop App)")
            
            gr.Markdown("""
            ---
            
            ### 💡 Why Cloud Services for Videos?
            
            **Local Processing (on your laptop):**
            - 🐌 10-second video: 30-50 minutes
            - 🔥 Laptop gets VERY hot
            - 🌪️ Fans at maximum speed
            - ⚠️ Can't use laptop during processing
            
            **Cloud Services (recommended):**
            - ⚡ 10-second video: 3-5 minutes
            - 😊 Laptop stays cool
            - 🎯 Professional quality
            - ✅ Can use laptop normally
            
            ### 🔒 Privacy Note:
            
            All services listed are reputable companies with privacy policies.
            Your videos are processed on their servers and can typically be deleted after download.
            Read each service's privacy policy if you have concerns about sensitive content.
            """)
        
        # Settings & Info
        with gr.Tab("⚙️ Settings & Info"):
            gr.Markdown(f"""
            ### System Information
            
            **🖥️ Hardware Status:**
            - Device: {DEVICE}
            - GPU: {'Available' if torch.cuda.is_available() else 'Not Available'}
            - CUDA Version: {torch.version.cuda if torch.cuda.is_available() else 'N/A'}
            
            **📦 Installed Models:**
            - Stable Diffusion 1.5 (Local)
            - Optimized for RTX 3050
            
            **🔧 Optimization Features:**
            - ✅ Half-precision (FP16)
            - ✅ Attention slicing
            - ✅ Memory-efficient attention
            
            **💾 Output Location:**
            - `/home/claude/ai_generator/outputs/`
            
            **🌐 API Status:**
            - Replicate: {'✅ Configured' if REPLICATE_API_TOKEN else '⚠️ Not configured'}
            
            ---
            
            ### Quick Start Guide
            
            1. **Generate Images**: Use the "Text-to-Image" tab with your RTX 3050
            2. **Generate Videos**: Set up Replicate API or use free Hugging Face Spaces
            3. **Animate Images**: Use "Image-to-Video" tab to bring images to life
            
            ### Pro Tips
            
            - Start with 512x512 images for fast generation
            - Use descriptive prompts with style keywords
            - Experiment with different negative prompts
            - Save your favorite settings for reuse
            """)
    
    return demo

def main():
    """Main application entry point"""
    
    print("=" * 60)
    print("🚀 AI IMAGE & VIDEO GENERATOR WITH UPSCALING")
    print("=" * 60)
    print(f"Device: {DEVICE}")
    print(f"CUDA Available: {torch.cuda.is_available()}")
    
    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")
        print(f"VRAM: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
    
    print(f"RealESRGAN Available: {REALESRGAN_AVAILABLE}")
    print("=" * 60)
    
    # Initialize models
    if not initialize_models():
        print("⚠️  Model initialization failed. Check your setup.")
        return
    
    # Initialize upscaler (optional)
    if REALESRGAN_AVAILABLE:
        initialize_upscaler()
    else:
        print("💡 Install RealESRGAN for AI upscaling: pip install realesrgan")
    
    # Create and launch interface
    demo = create_interface()
    
    print("\n🌐 Launching web interface...")
    print("📱 Access the app at: http://localhost:7860")
    print("🌍 Or share publicly with: share=True")
    print("\n💡 Press Ctrl+C to stop\n")
    
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,  # Set to True to create public link
        show_error=True
    )

if __name__ == "__main__":
    main()
