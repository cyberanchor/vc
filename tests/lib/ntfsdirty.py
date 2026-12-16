"""Set VOLUME_IS_DIRTY (0x0001) in the $Volume record of an NTFS image (and in its $MFTMirr copy).
Neither ntfs-3g nor ntfs3 leave the flag set when the VM is killed, so the flag is set by hand: this is exactly the on-disk state
Windows leaves after an unclean shutdown. usage: ntfsdirty.py IMAGE"""
import struct, sys

def set_dirty(path):
    f = open(path, 'r+b')
    boot = f.read(512)
    bps, spc = struct.unpack_from('<HB', boot, 0x0B)
    mft_lcn, mirr_lcn = struct.unpack_from('<QQ', boot, 0x30)
    cpr = struct.unpack_from('<b', boot, 0x40)[0]
    rec = cpr * bps * spc if cpr > 0 else 1 << -cpr
    done = []
    for name, lcn in (('$MFT', mft_lcn), ('$MFTMirr', mirr_lcn)):
        off = lcn * bps * spc + 3 * rec            # record 3 = $Volume
        f.seek(off); r = bytearray(f.read(rec))
        assert r[:4] == b'FILE', '%s record 3 is not a FILE record' % name
        a = struct.unpack_from('<H', r, 0x14)[0]
        while True:
            t, ln = struct.unpack_from('<II', r, a)
            if t == 0xFFFFFFFF: raise SystemExit('no $VOLUME_INFORMATION found')
            if t == 0x70:
                vo = struct.unpack_from('<H', r, a + 0x14)[0]
                p = a + vo + 10
                assert p < 510, 'flags would sit on a fixup boundary'
                flags = struct.unpack_from('<H', r, p)[0]
                struct.pack_into('<H', r, p, flags | 1)
                f.seek(off); f.write(r)
                done.append((name, hex(flags), hex(flags | 1)))
                break
            a += ln
    f.close()
    return done

if __name__ == '__main__':
    print(set_dirty(sys.argv[1]))
