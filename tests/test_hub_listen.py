"""How the Windows hub listener reads a hub's replies: no hub, and on any system.

The replies are made up here the way real hubs were heard to give them
(docs/windows/hub.md, "What a reply looks like"): 512 bytes, who answers, an error byte, the
command answered, a status byte, then for a table its type, its count and three
bytes a channel.
"""
import importlib.util
from pathlib import Path
import struct
import unittest

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'hub_listen.py'
spec = importlib.util.spec_from_file_location('hub_listen', PATH)
listen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(listen)

SILENT = (1, 0)         # a channel with nothing on it: its status is not 0


def reply(kind, entries, who=0, error=0, command=8, status=0):
    body = bytes([who, error, command, status]) + struct.pack('<H', kind) + bytes([len(entries)])
    for state, value in entries:
        body += struct.pack('<Bh', state, value)
    return body.ljust(512, b'\0')


def channels(count, answering):
    return [(0, answering[channel]) if channel in answering else SILENT for channel in range(count)]


class TableTests(unittest.TestCase):
    def test_the_listener_reads_tables_with_the_hub_files_reader(self):
        from orchestratorgb.devices import linkhub
        self.assertIs(listen.table, linkhub.table)


if __name__ == '__main__':
    unittest.main()
