# SPDX-License-Identifier: GPL-3.0-only
import subprocess,sys,os,ziglang
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
zig=[sys.executable,'-m','ziglang']
inc=Path(ziglang.__file__).parent/'lib'/'libc'/'include'/'any-windows-any'
subprocess.run(zig+['rc','/fo','app.res','app.rc'],check=True)
subprocess.run(zig+['cc','-target','x86_64-windows-gnu','-Os','-s','-nostdlib','-isystem',str(inc),'-fno-stack-protector','-Wl,--subsystem,windows','-Wl,-e,WinMainCRTStartup','launch.c','app.res','-lkernel32','-luser32','-o','../SubWink.exe'],check=True)
