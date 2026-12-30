"""Original, pre-labelled miniature pages. No reference labels go into a chat."""
from textwrap import dedent

# One controlled challenge per position. The source text varies by edition.
KINDS = ("library", "direction", "repeat", "handoff", "narration", "continuation", "initials", "empty")
BOOKS = {
    "H": ("Harbor 7", "Unit {} | {}", "[Listening]", "[Monologue]", "[Questions]"),
    "M": ("Meadow 7", "Lesson {} — {}", "Audio script", "Monologue", "Comprehension"),
    "O": ("Orbit 8", "## Module {}: {}", "【听力原文】", "【独白】", "【问题】"),
}

# Annotation notation: reference speaker, printed label (if any), spoken payload.
# A dash means this is a candidate but should not be recorded. Plain lines are
# structural context. Neither the dash nor the reference column is shown to Qwen.
PAGES = [
    ("H01", "At the library", "Leo,Mia", """
        [Warm-up]
        -~Mia: ~Do you like books?
        @script
        -~~Listen and write the time.
        Mia~Mia: ~Where shall we meet after class?
        Leo~Leo：~Let's meet at the library.
        Mia~Mia: ~Does four o'clock work for you?
        @end
        -~~When will they meet?
    """),
    ("M01", "At the library", "Jo,Pat", """
        @script
        Track 3.1
        Speaker | Text
        Jo~Jo | ~Can I borrow this guide to garden birds?
        Pat~Pat | ~Please bring it back by next Friday.
        Jo~Jo | ~May I take the field map too?
        Pat~Pat | ~It needs to stay in the library.
        @end
        -~~Which item can Jo take home?
        -~Answer key: ~The bird guide.
    """),
    ("O01", "At the library", "Eli,Rae", """
        @script
        提示：记录书架颜色。
        Rae~Rae — ~Can you see the blue shelf?
        Eli~Eli — ~It is behind the green desk.
        Rae~Rae — ~That is where the comics are.
        @end
        -~Eli — ~What colour is the desk?
    """),
    ("H02", "Bird walk", "Narrator", """
        @solo
        -~Directions: ~Listen and circle the animal.
        Narrator~~We are near the oak tree.
        Narrator~~Listen to the birds.
        Narrator~~Their calls tell us spring is here.
        @end
        -~~What can you hear?
    """),
    ("M02", "Signal box", "Narrator", """
        @solo
        -~~Listen and tick one picture.
        Narrator~~We are waiting at the crossing.
        Narrator~~Listen for the bell.
        Narrator~~It means the gate will close.
        @end
        -~~Which picture shows a crossing?
    """),
    ("O02", "Sound check", "Narrator", """
        @solo
        -~Instructions: ~Listen twice and choose an answer.
        Narrator~~The old bridge makes a strange noise.
        Narrator~~Listen again.
        Narrator~~That creak comes from the wooden boards.
        @end
        -~~Does the bridge sound new?
    """),
    ("H03", "Roll call", "Mia,Leo", """
        @script
        Leo~Leo: ~Ready?
        Mia~Mia: ~Ready!
        Leo~Leo: ~Ready?
        Mia~Mia: ~Wait for me.
        @end
        -~Mia: ~Who is ready?
    """),
    ("M03", "The echo", "Jo,Pat", """
        @script
        Speaker | Text
        Jo~Jo | ~Is anyone there?
        Pat~Pat | ~Is anyone there?
        Pat~Pat | ~Is anyone there?
        Jo~Jo | ~That's my echo!
        @end
        -~~How many voices do you hear?
    """),
    ("O03", "The rehearsal", "Nora,Finn", """
        @script
        -~Teacher notes: ~Play the exchange twice.
        Finn~Finn — ~Your turn.
        Nora~Nora — ~Your turn.
        Finn~Finn — ~Your turn.
        @end
        -~Answer: ~Three turns.
    """),
    ("H04", "The gate", "Kay,Sam,Lee", """
        @script
        Sam~Sam: ~Kay, do you have the key?
        Lee~Lee: ~Sam, it is in my bag.
        Lee~Lee: ~Kay will open the gate.
        Kay~Kay: ~Thank you, Lee.
        @end
        -~~Who has the key?
    """),
    ("M04", "The class garden", "Kim,Ben,Lina", """
        @script
        Speaker | Text
        Lina~Lina | ~Kim, can you find the cans?
        Ben~Ben | ~I can help Lina with the pots.
        Kim~Kim | ~Ben, look beside the gate.
        Lina~Lina | ~Let's start with the tomatoes.
        @end
        -~Ben | ~Where are the cans?
    """),
    ("O04", "On the island", "Eli,Rae,Finn", """
        @script
        Finn~Finn — ~I thought Rae had the map.
        Rae~Rae — ~Eli, it is in your pocket.
        Eli~Eli — ~Let me look.
        Eli~Eli — ~You were right, Rae!
        @end
        -~~Who found the map?
    """),
    ("H05", "The long walk", "Leo,Narrator,Mia", """
        @script
        Narrator~Narrator: ~Mia and Leo stop at a bench.
        Mia~Mia: ~Leo, we can rest here.
        Leo~Leo: ~I would like that.
        Narrator~Narrator: ~Mia puts down the bags.
        @end
        -~~Where do they stop?
    """),
    ("M05", "The curtain", "Jo,Pat,Narrator", """
        @script
        Narrator~Narrator | ~Jo steps onto the stage.
        Pat~Pat | ~Jo, can you see the audience?
        Jo~Jo | ~Only the front row.
        Narrator~Narrator | ~Pat raises the curtain.
        @end
        -~Narrator | ~Who raises the curtain?
    """),
    ("O05", "The last ferry", "Narrator,Finn,Nora", """
        @script
        Narrator~Narrator — ~A bell rings as two friends reach the ticket office.
        Nora~Nora — ~Is that the last boat?
        Finn~Finn — ~No. Our ferry is still here.
        Narrator~Narrator — ~Ten minutes later, they wave from the deck.
        【答案】
        -~~The tour boat left first.
    """),
    ("H06", "Next stop", "Kay,Sam", """
        @script
        Sam~Sam: ~We should get off soon.
        Sam~    ~The next stop is the museum.
        Kay~Kay: ~I'll ring the bell.
        @end
        -~~Where are they going?
    """),
    ("M06", "Packed lunch", "Pat,Jo", """
        @script
        Speaker | Text
        Pat~Pat | ~Did you bring lunch?
        Jo~Jo | ~I packed two sandwiches.
        Jo~    | ~One is for you.
        @end
        -~~How many sandwiches did Jo pack?
    """),
    ("O06", "Weather report", "Nora,Finn", """
        @script
        Nora~Nora — ~The rain has stopped.
        Nora~    ~We can walk to the pier.
        Finn~Finn — ~I will bring a coat.
        Finn~    ~It is still cold outside.
        @end
        -~~Is it warm?
    """),
    ("H07", "Platform number", "A. Lee,B. Lin", """
        @script
        A. Lee~A. Lee: ~The train leaves at 6:30.
        B. Lin~B. Lin: ~Which platform?
        A. Lee~A. Lee: ~Platform six.
        @end
        -~A. ~Platform seven.
        -~B. ~Platform six.
    """),
    ("M07", "Visit time", "B. Young,A. Young", """
        @script
        Speaker | Text
        A. Young~A. Young | ~The tour ends at noon.
        B. Young~B. Young | ~We can eat at 12:15.
        A. Young~A. Young | ~That sounds good.
        @end
        -~A. ~At noon.
        -~B. ~After lunch.
    """),
    ("O07", "The blue team", "D. May,C. May", """
        @script
        D. May~D. May — ~Our race starts at ten.
        C. May~C. May — ~Can we meet at 9:45?
        D. May~D. May — ~Meet me by the blue flag.
        @end
        -~C. ~The blue flag.
        -~D. ~The red flag.
    """),
    ("H08", "No transcript", "Leo,Mia", """
        @script
        Track 17
        -~~Listen and choose a picture.
        @end
        -~Mia: ~Which picture is correct?
        -~Leo: ~The second one.
    """),
    ("M08", "No transcript", "Pat,Jo", """
        @script
        Speaker | Text
        Track 9.2
        @end
        -~Jo | ~Where is the ticket?
        -~Pat | ~It is in the box.
    """),
    ("O08", "The missing notebook", "Nora,Finn", """
        @script
        Track 02
        @end
        -~~Where was the notebook found?
        【答案】
        -~~On the desk.
    """),
]


def fixtures():
    for key, title, names, page in PAGES:
        edition, heading, dialogue, solo, end = BOOKS[key[0]]
        markers = {"@script": dialogue, "@solo": solo, "@end": end}
        cast = names.split(",")
        number = int(key[1:])
        lines = []
        for n, raw in enumerate([heading.format(number, title), *dedent(page).strip().splitlines()], 1):
            text, role = "", None
            if "~" in raw:
                speaker, prefix, text = raw.split("~")
                role = None if speaker == "-" else speaker
                if role and role not in cast:
                    raise ValueError(key)
                raw = prefix + text
            lines.append(dict(id=f"L{n:02d}", raw=markers.get(raw, raw), text=text, role=role))
        yield dict(id=key, edition=edition, title=title, category=KINDS[number-1], cast=cast, lines=lines)
