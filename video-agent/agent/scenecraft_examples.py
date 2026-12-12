"""Two worked examples the visual director sees in its prompt (and the renderer tests draw): the picture for a line, one <g> per element, each with its own motion.
Single quotes inside the SVG so the model can put it in a JSON string without escaping."""

SHOPS = [("Raju Cafe", 40, "$accent"), ("Style Hub", 300, "#E5484D"), ("Glow Salon", 560, "#7C6CF0"), ("Fit Gym", 820, "#3DD68C")]


def _shop(name: str, x: int, col: str) -> str:
    return (f"<g data-in='slide-up' data-at='gali'><rect x='{x}' y='330' width='220' height='56' rx='12' fill='{col}'/>"
            f"<text x='{x + 110}' y='370' font-size='32' text-anchor='middle' fill='#FFFFFF'>{name}</text>"
            f"<use href='#shop' x='{x}' y='392' width='220' height='220' fill='{col}'/>"
            f"<rect x='{x}' y='392' width='220' height='220' rx='14' fill='none' stroke='$edge' stroke-width='4'/></g>")


GALI = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1080 1000'>"
        "<g data-in='fade'><rect x='0' y='640' width='1080' height='150' fill='$card'/>"
        "<path d='M0 715H1080' stroke='$muted' stroke-width='6' stroke-dasharray='40 30'/></g>"
        + "".join(_shop(*s) for s in SHOPS) +
        "<g data-in='pop' data-at='Instagram'><rect x='240' y='830' width='600' height='110' rx='55' fill='$accent'/>"
        "<use href='#camera' x='290' y='853' width='64' height='64' fill='$ink'/>"
        "<text x='600' y='905' font-size='56' text-anchor='middle' fill='$ink'>INSTAGRAM</text></g>"
        "<g data-in='pop' data-at='gali' data-loop='float'><use href='#person' x='480' y='520' width='110' height='110' fill='$muted'/></g>"
        "</svg>")

PAISA = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1080 1000'>"
         "<g data-in='pop'><rect x='360' y='430' width='360' height='300' rx='36' fill='$card' stroke='$accent' stroke-width='8'/>"
         "<use href='#note' x='440' y='480' width='200' height='200' fill='$accent'/></g>"
         "<g data-in='slide-right' data-at='Paisa' data-loop='flow-right'><use href='#coin' x='40' y='540' width='110' height='110' fill='$accent'/></g>"
         "<g data-in='slide-right' data-at='Paisa' data-loop='flow-right' data-delay='0.5'><use href='#coin' x='40' y='540' width='110' height='110' fill='$accent'/></g>"
         "<g data-in='fade' data-at='kha' data-loop='flow-right'><use href='#coin' x='740' y='540' width='110' height='110' fill='$bad'/></g>"
         "<g data-in='fade' data-at='kha' data-loop='flow-right' data-delay='0.5'><use href='#coin' x='740' y='540' width='110' height='110' fill='$bad'/></g>"
         "<g data-in='pop' data-at='jata' data-loop='pulse'><use href='#question' x='450' y='150' width='180' height='180' fill='$hot'/></g>"
         "<g data-in='slide-up' data-at='hai'><text x='540' y='850' font-size='74' text-anchor='middle' fill='$text'>KAHAN GAYA?</text></g>"
         "</svg>")
