"""Generate a small rights-clear motion fixture for the ComfyUI workflow."""
from math import cos, pi, sin
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

path = Path(sys.argv[1])
width, height = 640, 360
command = ["ffmpeg", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{width}x{height}", "-r", "12", "-i", "-", "-an", "-c:v", "libx264",
           "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           str(path)]
font = ImageFont.load_default(size=18)
display = ImageFont.load_default(size=36)
with subprocess.Popen(command, stdin=subprocess.PIPE) as ffmpeg:
    with ffmpeg.stdin as video:
        for index in range(72):
            tick = 2*pi*index/72
            image = Image.new("RGB", (width,height))
            d = ImageDraw.Draw(image)
            for y in range(height):
                d.line((0,y,width,y),fill=(21+y//16,32+y//10,53+y//7))
            for x in range(20,width,24):
                d.line((x,56,x,294),fill=(47,63,87),width=1)
            for y in range(56,295,24):
                d.line((20,y,width-20,y),fill=(47,63,87),width=1)
            d.rectangle((20,56,width-20,294),outline=(83,116,138),width=1)
            for layer in range(5):
                points = [(x, 191+int((34+5*layer)*sin(x/58+tick+layer*.23)
                           + 12*cos(x/28-tick*2))) for x in range(22,width-21,2)]
                d.line(points,fill=(35+19*layer,105+23*layer,132+20*layer),width=2)
            d.ellipse((491+34*cos(tick),111+16*sin(tick),513+34*cos(tick),133+16*sin(tick)),
                      fill=(239,166,97),outline=(252,213,151),width=2)
            d.text((25,8),"ARIADNE MARK",font=display,fill=(241,242,250))
            d.text((26,311),"COMFYUI VIDEO FIXTURE",font=font,fill=(177,202,219))
            d.text((522,311),f"FRAME {index+1:02d}",font=font,fill=(177,202,219))
            video.write(image.tobytes())
    if ffmpeg.wait():
        raise RuntimeError("Fixture encoding failed")
