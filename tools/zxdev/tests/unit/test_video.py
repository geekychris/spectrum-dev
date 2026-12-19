from zxdev import video


def _blank():
    return bytearray(6912)


def test_rgb333():
    assert video.rgb333(0) == (0, 0, 0)
    assert video.rgb333(0x1FF) == (255, 255, 255)
    assert video.rgb333(0b111_000_000) == (255, 0, 0)
    assert video.rgb333(0b000_000_111) == (0, 0, 255)


def test_render_ula_pixel_and_attr():
    s = _blank()
    s[0] = 0x80                    # y=0, x=0 ink
    s[6144] = 0b00_010_001         # paper red(2), ink blue(1), normal
    img = video.render_ula(bytes(s))
    assert img.size == (256, 192)
    assert img.getpixel((0, 0)) == (0, 0, 0xC0)
    assert img.getpixel((1, 0)) == (0xC0, 0, 0)


def test_render_ula_line_addressing():
    s = _blank()
    s[0x0100] = 0x80               # second pixel row (y=1) of the first cell
    img = video.render_ula(bytes(s))
    assert img.getpixel((0, 1)) == (0, 0, 0)            # default attr 0: ink = paper = black
    s[6144] = 0b00_000_111                              # ink white
    img = video.render_ula(bytes(s))
    assert img.getpixel((0, 1)) == (0xC0, 0xC0, 0xC0) and img.getpixel((1, 1)) == (0, 0, 0)
    assert img.getpixel((0, 0)) == (0, 0, 0)            # row 0 untouched
    s = _blank()
    s[0x0020] = 0x01               # y=8 -> second character row, last pixel of cell
    s[6144 + 32] = 0b01_000_100    # bright, ink green
    assert video.render_ula(bytes(s)).getpixel((7, 8)) == (0, 0xFF, 0)


def test_render_ula_flash():
    s = _blank()
    s[0] = 0x80
    s[6144] = 0b10_010_001         # flash, paper red, ink blue
    assert video.render_ula(bytes(s), flash_phase=False).getpixel((0, 0)) == (0, 0, 0xC0)
    assert video.render_ula(bytes(s), flash_phase=True).getpixel((0, 0)) == (0xC0, 0, 0)


def test_render_layer2_mode0_transparency():
    data = bytearray(256 * 192)
    data[0] = 5
    data[1] = 0xE3
    pal = [0] * 256
    pal[5] = 0b111_000_000
    img = video.render_layer2(bytes(data), pal, 0, 0xE3)
    assert img.size == (256, 192)
    assert img.getpixel((0, 0)) == (255, 0, 0)
    assert img.getpixel((1, 0)) == (255, 0, 255)       # transparent hole
    rgba = video.render_layer2(bytes(data), pal, 0, 0xE3, transparent=True)
    assert rgba.getpixel((1, 0))[3] == 0 and rgba.getpixel((0, 0))[3] == 255
