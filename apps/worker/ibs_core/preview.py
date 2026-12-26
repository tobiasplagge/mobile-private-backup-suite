"""Image decoder, run as a short-lived child process: stdin image -> stdout JPEG."""
import io
import subprocess
import sys


def render(data: bytes, edge: int) -> bytes | None:
    try:
        done = subprocess.run([sys.executable, "-I", __file__, str(edge)], input=data,
                              capture_output=True, timeout=60, check=True)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout or None


def main() -> None:
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2, 1536 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (50, 50))
    import pillow_heif
    from PIL import Image, ImageOps

    pillow_heif.register_heif_opener()
    Image.MAX_IMAGE_PIXELS = 100_000_000
    edge = int(sys.argv[1])
    with Image.open(io.BytesIO(sys.stdin.buffer.read())) as image:
        result = ImageOps.exif_transpose(image).convert("RGB")
        result.thumbnail((edge, edge))
        out = io.BytesIO()
        result.save(out, "JPEG", quality=82)
    sys.stdout.buffer.write(out.getvalue())


if __name__ == "__main__":
    main()
