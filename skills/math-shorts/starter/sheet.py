"""Contact sheet of a film: python sheet.py film.mp4 [sheet.jpg]. Needs ffmpeg and ffprobe on the PATH."""
import subprocess
import sys
from pathlib import Path

film = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else film.with_suffix(".sheet.jpg")
seconds = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(film)]))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(film), "-vf", f"fps=12/{seconds},scale=270:-1,tile=6x2",
                "-frames:v", "1", str(out)], check=True)
print(f"{out}  ({seconds:.1f} s)")
