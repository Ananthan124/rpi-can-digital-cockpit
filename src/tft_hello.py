#!/usr/bin/env python3
"""Optional: "Hello World" on a 1.8 inch ST7735 TFT, wired to the Pi's SECOND SPI bus (SPI1).

Why SPI1? The MCP2515 CAN module owns SPI0 chip select CE0. A TFT on the same
chip select would listen to the CAN traffic and corrupt both. SPI1 is free.

Needs this line in /boot/firmware/config.txt (then reboot):
    dtoverlay=spi1-1cs
(Use exactly 1cs. The 3cs version would take GPIO17, which the LED/DHT22 use.)

Wiring (BCM numbers):  SCK=GPIO21  MOSI=GPIO20  CS=GPIO27  DC=GPIO25  RST=GPIO24
                       VCC=3.3V  GND=GND  backlight (LED/BL)=3.3V
"""

import board
import busio
import digitalio
from adafruit_rgb_display import st7735
from PIL import Image, ImageDraw, ImageFont

BORDER = 10
FONTSIZE = 20
BAUDRATE = 8_000_000  # the old file used 125000 here. That is the CAN bitrate, not an SPI speed.

CS_PIN = board.D27  # plain GPIO chip select, driven by the display library
DC_PIN = board.D25
RST_PIN = board.D24

spi = busio.SPI(
    clock=getattr(board, "SCLK_1", None) or board.SCK_1,
    MOSI=board.MOSI_1,
    MISO=board.MISO_1,
)

display = st7735.ST7735R(
    spi,
    cs=digitalio.DigitalInOut(CS_PIN),
    dc=digitalio.DigitalInOut(DC_PIN),
    rst=digitalio.DigitalInOut(RST_PIN),
    rotation=90,
    baudrate=BAUDRATE,
    bgr=True,  # if red and blue look swapped on your panel, change to False
)

# After rotation 90 the library already reports width and height the right way round.
width, height = display.width, display.height

image = Image.new("RGB", (width, height))
draw = ImageDraw.Draw(image)

draw.rectangle((0, 0, width, height), fill=(0, 255, 0))
draw.rectangle(
    (BORDER, BORDER, width - BORDER - 1, height - BORDER - 1), fill=(170, 0, 136)
)

try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", FONTSIZE)
except OSError:
    font = ImageFont.load_default()  # sudo apt install fonts-dejavu-core for the nicer font

text = "Hello World!"
# font.getsize() was removed in Pillow 10, textbbox() is the replacement.
left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
text_w, text_h = right - left, bottom - top
draw.text(
    ((width - text_w) // 2 - left, (height - text_h) // 2 - top),
    text,
    font=font,
    fill=(255, 255, 0),
)

display.image(image)  # push the whole picture to the screen once, at the end
print("Done. You should see 'Hello World!' on the TFT.")
