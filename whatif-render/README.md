# What-if reels: final 1080p render (RTX PC)

Put this folder at C:\tmp\z (scripts use /tmp/z paths, which Windows reads as C:\tmp\z).

1. python -m venv C:\tmp\bv ; C:\tmp\bv\Scripts\pip install bpy numpy pillow imageio-ffmpeg
2. Test GPU + look: set GPU=1, RES=1080, SPP=128, then from C:\tmp\z:
   C:\tmp\bv\Scripts\python m01.py test 3.0 24.5
3. Render frames (resumable, skips existing PNGs), each reel into f\m0N:
   GPU=1 RES=1080 SPP=128 OUT=/tmp/z/f/m01  python m01.py 0 99999   (same for m02, m03)
4. Composite (grade, camera moves, readouts, captions) + mux the finished audio:
   python make_m.py m01 /tmp/z/f/m01 --mux /tmp/z/audio/m01.m4a  -> final\m01_*.mp4
