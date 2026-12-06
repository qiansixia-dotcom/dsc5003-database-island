import argparse
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw


def cutout(source, destination):
    image = Image.open(source).convert("RGBA")
    image.thumbnail((640, 640), Image.Resampling.LANCZOS)
    width, height = image.size
    barrier = Image.new("L", image.size)
    barrier.putdata([255 if min(pixel[:3]) < 230 else 0 for pixel in image.convert('RGB').get_flattened_data()])
    drawing = ImageDraw.Draw(barrier)
    drawing.line([(int(width*0.39), int(height*0.177)), (int(width*0.415), int(height*0.15))], fill=255, width=5)
    drawing.line([(int(width*0.796), int(height*0.175)), (int(width*0.853), int(height*0.224))], fill=255, width=5)
    boundary = barrier.load()
    pixels = image.load()
    pending = deque([(column, 0) for column in range(width)] + [(column, height-1) for column in range(width)] + [(0, row) for row in range(height)] + [(width-1, row) for row in range(height)])
    visited = set()
    while pending:
        column, row = pending.popleft()
        if not (0 <= column < width and 0 <= row < height) or (column, row) in visited:
            continue
        visited.add((column, row))
        if boundary[column, row]:
            continue
        pixels[column, row] = (*pixels[column, row][:3], 0)
        pending.extend([(column-1, row), (column+1, row), (column, row-1), (column, row+1)])
    for horizontal, vertical in [(0.6, 0.32), (0.6, 0.84)]:
        red, green, blue, alpha = pixels[int(width*horizontal), int(height*vertical)]
        if min(red, green, blue) < 245 or alpha != 255:
            raise ValueError(f"白色头部或身体被误抠，拒绝导出：{horizontal},{vertical} {(red,green,blue,alpha)}")
    if pixels[0, 0][3] != 0:
        raise ValueError("外围背景未去除。")
    image.save(destination, format="WEBP", lossless=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    cutout(arguments.source, arguments.destination)
