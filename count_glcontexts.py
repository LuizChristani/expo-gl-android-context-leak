#!/usr/bin/env python3
"""Count live expo.modules.gl.GLContext objects in a running debuggable app."""
import argparse
import os
import struct
import subprocess
import tempfile
import time

CLASS_NAME = b"expo/modules/gl/GLContext"
TYPE_SIZES = {4: 1, 5: 2, 6: 4, 7: 8, 8: 1, 9: 2, 10: 4, 11: 8}
# Bytes following the object id in each GC root record, in units of (ids, bytes).
ROOTS = {0xFF: (0, 0), 0x01: (1, 0), 0x02: (0, 8), 0x03: (0, 8), 0x04: (0, 4), 0x05: (0, 0),
         0x06: (0, 4), 0x07: (0, 0), 0x08: (0, 8), 0x89: (0, 0), 0x8A: (0, 0), 0x8B: (0, 0),
         0x8C: (0, 0), 0x8D: (0, 0), 0x8E: (0, 8)}
JNI_GLOBAL = 0x01


def adb(serial, *args):
    command = ["adb"] + (["-s", serial] if serial else []) + list(args)
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def dump_heap(serial, package, local_path):
    remote = f"/data/local/tmp/{package}.hprof"
    pid = adb(serial, "shell", "pidof", package).strip()
    # -g runs a garbage collection before dumping.
    adb(serial, "shell", "am", "dumpheap", "-g", pid, remote)
    try:
        previous, stable = -1, 0
        while stable < 3:
            time.sleep(1)
            size = int(adb(serial, "shell", "stat", "-c", "%s", remote).strip())
            stable = stable + 1 if size == previous and size > 0 else 0
            previous = size
        adb(serial, "pull", remote, local_path)
    finally:
        adb(serial, "shell", "rm", "-f", remote)


def count(data):
    """Return (instances, instances that are JNI global roots)."""
    pos = data.index(b"\0") + 1
    id_size = struct.unpack_from(">I", data, pos)[0]
    pos += 12

    def read_id(at):
        return int.from_bytes(data[at:at + id_size], "big")

    strings, class_names, segments = {}, {}, []
    while pos < len(data):
        tag = data[pos]
        length = struct.unpack_from(">I", data, pos + 5)[0]
        body = pos + 9
        if tag == 0x01:
            strings[read_id(body)] = data[body + id_size:body + length]
        elif tag == 0x02:
            class_names[read_id(body + 4)] = read_id(body + 8 + id_size)
        elif tag in (0x0C, 0x1C):
            segments.append((body, body + length))
        pos = body + length

    targets = {c for c, s in class_names.items()
               if strings.get(s, b"").replace(b".", b"/") == CLASS_NAME}
    instances, global_roots = set(), set()
    for pos, end in segments:
        while pos < end:
            tag = data[pos]
            pos += 1
            if tag in ROOTS:
                if tag == JNI_GLOBAL:
                    global_roots.add(read_id(pos))
                ids, extra = ROOTS[tag]
                pos += id_size * (1 + ids) + extra
            elif tag == 0xFE:  # heap dump info
                pos += 4 + id_size
            elif tag == 0x90:  # unreachable
                pos += id_size
            elif tag == 0x20:  # class dump
                pos += id_size * 7 + 8
                entries = struct.unpack_from(">H", data, pos)[0]
                pos += 2
                for _ in range(entries):  # constant pool
                    kind = data[pos + 2]
                    pos += 3 + TYPE_SIZES.get(kind, id_size)
                entries = struct.unpack_from(">H", data, pos)[0]
                pos += 2
                for _ in range(entries):  # static fields
                    kind = data[pos + id_size]
                    pos += id_size + 1 + TYPE_SIZES.get(kind, id_size)
                entries = struct.unpack_from(">H", data, pos)[0]
                pos += 2 + entries * (id_size + 1)  # instance fields
            elif tag == 0x21:  # instance dump
                obj = read_id(pos)
                if read_id(pos + id_size + 4) in targets:
                    instances.add(obj)
                length = struct.unpack_from(">I", data, pos + 2 * id_size + 4)[0]
                pos += 2 * id_size + 8 + length
            elif tag == 0x22:  # object array
                length = struct.unpack_from(">I", data, pos + id_size + 4)[0]
                pos += 2 * id_size + 8 + length * id_size
            elif tag in (0x23, 0xC3):  # primitive array
                length, kind = struct.unpack_from(">IB", data, pos + id_size + 4)
                pos += id_size + 9 + (length * TYPE_SIZES[kind] if tag == 0x23 else 0)
            else:
                raise ValueError(f"Unknown heap dump tag 0x{tag:x}")
    return len(instances), len(instances & global_roots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s", "--serial", help="adb device serial")
    parser.add_argument("-p", "--package", default="com.example.expoglleak")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "heap.hprof")
        dump_heap(args.serial, args.package, path)
        with open(path, "rb") as file:
            instances, global_roots = count(file.read())
    print(f"live GLContext instances: {instances} (JNI global roots: {global_roots})")


if __name__ == "__main__":
    main()
