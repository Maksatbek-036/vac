import struct
import platform

# Выведет 32 или 64
bits = struct.calcsize("P") * 8
print(f"Архитектура Python: {bits}-bit")
print(f"Версия: {platform.python_version()}")