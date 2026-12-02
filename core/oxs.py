"""Export a Pattern as an .oxs file (Open Cross Stitch XML), which cross stitch and bead
editors and trackers can open (Cross Stitch Saga, KG-Chart, Pattern Keeper, ...).

One file, always the whole pattern: a bead is written as a full stitch in its own palette entry."""
from xml.sax.saxutils import quoteattr

# Pattern symbols are drawn by the reading app; these numbers only have to be distinct.
SOFTWARE = "Pixel Art to Beads (PA2B)"


def _hex(rgb):
    return "%02X%02X%02X" % tuple(int(v) for v in rgb)


def render_oxs(pattern, title="", author=""):
    """Pattern -> .oxs XML text. Palette index 0 is the cloth, as the format expects."""
    ny, nx = pattern.shape
    legend = pattern.legend("code")
    index = {c["ref"]: n for n, c in enumerate(legend, 1)}
    refs = pattern.palette.refs

    out = ['<?xml version="1.0" encoding="UTF-8"?>', "<chart>",
           '<format comments01="" comments02="" />',
           "<properties oxsversion=\"1.0\" software={s} software_version=\"1.0\" "
           "chartheight=\"{h}\" chartwidth=\"{w}\" charttitle={t} author={a} copyright=\"\" "
           "instructions=\"\" stitchesperinch=\"14\" stitchesperinch_y=\"14\" "
           "palettecount=\"{n}\" />".format(
               s=quoteattr(SOFTWARE), h=ny, w=nx, t=quoteattr(title), a=quoteattr(author),
               n=len(legend) + 1),
           "<palette>",
           '<palette_item index="0" number="cloth" name="cloth" color="FFFFFF" '
           'printcolor="FFFFFF" blendcolor="nil" comments="" strands="2" symbol="0" '
           'dashpattern="" misc1="" misc2="" thickness="1" />']
    for c in legend:
        n = index[c["ref"]]
        hexcolor = _hex(c["rgb"])
        out.append(
            f'<palette_item index="{n}" number={quoteattr(c["ref"])} name={quoteattr(c["name"])} '
            f'color="{hexcolor}" printcolor="{hexcolor}" blendcolor="nil" comments="" '
            f'strands="2" symbol="{n}" dashpattern="" misc1="" misc2="" thickness="1" />')
    out.append("</palette>")
    out.append("<fullstitches>")
    for y in range(ny):
        for x in range(nx):
            i = pattern.cells[y, x]
            if i >= 0:
                out.append(f'<stitch x="{x}" y="{y}" palindex="{index[refs[i]]}" />')
    out += ["</fullstitches>", "<partstitches />", "<backstitches />",
            "<ornaments_inc_knots_and_beads />", "<commentboxes />", "</chart>"]
    return "\n".join(out) + "\n"
