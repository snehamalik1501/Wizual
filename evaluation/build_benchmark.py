"""Generate original fictional training manuals and their page-level answer keys."""
from pathlib import Path
import json
import pymupdf

ROOT = Path(__file__).parent
BOOKS = {
    "Museum": [
        "Fossil casting|clay model|mould bench|replica shelf|mark the base|the original and the copy look alike|pale blue",
        "Coin display|coin tray|date sorter|glass case|sort by year|visitors compare designs across decades|bronze",
        "Map repair|torn atlas|paper press|flat drawer|align the edges|a shifted coastline changes the route|green",
        "Portrait scanning|framed print|camera stand|image archive|remove the frame|glass reflections hide brush strokes|violet"],
    "Garden": [
        "Seed exchange|seed packet|counting board|swap box|record the variety|similar seeds grow into different plants|orange",
        "Rain collection|roof gutter|leaf screen|storage barrel|clear the mesh|fallen leaves slow water flow|blue",
        "Flower drying|fresh bloom|drying rack|herbarium|separate the petals|overlapping petals trap moisture|pink",
        "Compost sorting|garden scraps|sorting fork|compost bin|remove plastic tags|plastic remains after the scraps break down|brown"],
    "Theatre": [
        "Costume fitting|wardrobe rail|fitting room|stage rack|label each hanger|actors change clothes in the dark|red",
        "Sound rehearsal|microphone|mixing desk|monitor speaker|mute unused channels|open microphones pick up backstage noise|gold",
        "Prop painting|wooden prop|paint booth|drying shelf|test the colour|the stage lights change its appearance|indigo",
        "Ticket printing|booking list|ticket printer|box office|check seat numbers|duplicate seats lead to disputes|teal"],
    "Library": [
        "Book returns|return slot|barcode reader|sorting cart|scan each volume|a missed scan leaves the loan active|purple",
        "Journal binding|loose issues|binding press|periodical shelf|check issue numbers|a gap leaves an incomplete volume|navy",
        "Audio lending|disc case|listening desk|loan locker|check the track list|bonus tracks differ across editions|yellow",
        "Poster storage|rolled poster|flattening table|map cabinet|measure the sheet|oversized posters crease in small drawers|grey"],
    "Observatory": [
        "Star tracing|sky chart|tracing table|constellation board|mark north|rotated charts reverse the apparent direction|silver",
        "Lunar sketching|moon image|grid overlay|sketch pad|record the phase|shadows change the visible crater shapes|white",
        "Meteor counting|event log|time sorter|night report|synchronise clocks|observers may record the same streak twice|lime",
        "Spectral plotting|light sample|prism stand|colour strip|dim the room|stray light hides faint bands|amber"]
}


def page(pdf, title, subtitle, paragraphs, flow=None):
    p = pdf.new_page()
    p.insert_text((46, 52), title, fontsize=13, color=(.05,.4,.45))
    p.insert_text((46, 98), subtitle, fontsize=24, fontname="hebo")
    y = 138
    for paragraph in paragraphs:
        remaining = p.insert_textbox((46,y,548,y+170), paragraph, fontsize=13, lineheight=1.45)
        assert remaining >= 0
        y += 190 - remaining
    if flow:
        for i, label in enumerate(flow):
            x = 46 + 180*i
            p.draw_rect((x,585,x+142,646), fill=(.86,.95,.96), color=(.1,.4,.45))
            assert p.insert_textbox((x+3,605,x+139,645),label,fontsize=12,align=1) >= 0
            if i:
                p.draw_polyline([(x-15,610),(x-6,615),(x-15,620)])
                p.draw_line((x-34,615),(x-6,615))
    p.insert_text((46,790), f"Training edition   /   Fictional scenario     -     {p.number+1}")


def build():
    items = []
    for n, (book, entries) in enumerate(BOOKS.items()):
        pdf = pymupdf.open()
        for i, entry in enumerate(entries):
            name, start, middle, end, task, reason, colour = entry.split("|")
            a, b = 2*i+1, 2*i+2
            page(pdf, book + "   /   Student handbook", name + " procedure", [
                f"Begin the {name.lower()} session with the assigned partner. The first person prepares the materials and the second checks the record. Before passing anything on, {task}.",
                f"Why does this matter? The team introduced this check because {reason}. If the check is skipped, pause the exercise and repeat it before signing the log.",
                f"At the end of a practice round the observer writes a short note explaining what changed. Compare this note with the previous round. Keep the original entry visible even when a correction is needed.",
                f"Identification: use the {colour} card for {name.lower()}. Place it beside the log so the next team can recognise the session. The colour identifies the activity, not its completion status."])
            page(pdf, book + "   /   Process diagrams", name + " route", [
                f"The {name.lower()} diagram tracks a single handoff sequence. Read the arrows from left to right. Start at the left box and trace the path to the destination without jumping over a stage.",
                f"The middle stage is the {middle}. This is the transfer point. The destination on the right is where the sequence ends. For the return exercise, trace the same links backwards.",
                "Cover the labels and reconstruct the sequence from memory. Ask a partner to point to the first and last boxes. If your answers differ, uncover one box at a time and compare the direction of each arrow."],
                [start,middle,end])

            def add(kind, question, answer, pages):
                items.append(dict(id=f"{book}-{i+1}-{len(items)+1:03}", pdf=book+".pdf",
                                  split="dev" if n < 3 else "test", category=kind,
                                  question=question, reference=answer, pages=pages))
            add("factual", f"Which colour card identifies {name.lower()}?", colour, [a])
            add("conceptual", f"In {name.lower()}, why should the team {task}?", reason, [a])
            add("diagram", [f"What comes directly after {start} in the diagram?",
                            f"Where does the {name.lower()} route end?",
                            f"Which box feeds into {middle}?",
                            f"Which stage connects {start} to {end}?"][i],
                [middle,end,start,middle][i], [b])
            if i < 2:
                add("factual", f"Name the transfer point for {name.lower()}.", middle, [b])
            if i < 3:
                add("multi-page", [f"For {name.lower()}, give the card colour and the last box.",
                                   f"Which check comes before the {name.lower()} handoff and where does the sequence begin?",
                                   f"For {name.lower()}, pair the identification colour with the transfer point."][i],
                    [f"{colour}; {end}",f"{task}; {start}",f"{colour}; {middle}"][i], [a,b])
                add("unanswerable", [f"How many minutes does {name.lower()} take?",
                                     f"Who designed the {name.lower()} workflow?",
                                     f"What is the budget for {name.lower()} supplies?"][i],
                    "Not stated in this handbook.", [])
        pdf.save(ROOT/"books"/(book+".pdf"), deflate=True)
        pdf.close()
    (ROOT/"benchmark.json").write_text(json.dumps(items,indent=2),encoding="utf8")


if __name__ == "__main__":
    build()
