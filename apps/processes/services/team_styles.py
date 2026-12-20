import math

from django.utils.translation import get_language, gettext as _, gettext_noop

# Talena team styles language batch 1

_TEAM_STYLE_TRANSLATION_STRINGS = (
    gettext_noop('Catalyst'),
    gettext_noop('Director'),
    gettext_noop('Energiser'),
    gettext_noop('Architect'),
    gettext_noop('Harmoniser'),
    gettext_noop('Analyst'),
    gettext_noop('Auditor'),
    gettext_noop('Connector'),
    gettext_noop('Explore'),
    gettext_noop('Lead'),
    gettext_noop('Deliver'),
    gettext_noop('Critically review'),
    gettext_noop('Looks for creative and innovative solutions and ideas. Brings new insight and new approaches to the team.'),
    gettext_noop('May dismiss established approaches too quickly, overcomplicate issues or develop solutions that are more complex than necessary.'),
    gettext_noop('May communicate spontaneously and move quickly between ideas.'),
    gettext_noop('Show genuine interest, allow room for creativity and ask questions that help develop the idea.'),
    gettext_noop('Rejecting ideas before exploring them, or moving immediately into detailed facts and restrictions.'),
    gettext_noop('Coordinates the group, clarifies needs and goals, and delegates accordingly. Brings clarity and decisiveness to the team.'),
    gettext_noop('May become overly directive, move ahead too quickly or pursue their own agenda without giving enough space to other views.'),
    gettext_noop('May focus on tasks, direction and strategy and can sometimes appear relatively businesslike or distant.'),
    gettext_noop('Be clear, rational and businesslike. Focus on the task, expected outcomes and areas of responsibility.'),
    gettext_noop('Losing focus on the task, becoming overly personal or failing to deliver what has been agreed.'),
    gettext_noop('Gets things done and drives the team forward. Brings energy and a sense of motivation to the team.'),
    gettext_noop('May weaken focus by pursuing too many things at once or changing direction quickly. Can appear forceful or impatient with people who work at a slower pace.'),
    gettext_noop('May communicate quickly, directly and with a strong sense of pace.'),
    gettext_noop('Maintain momentum, focus on the most important details, show confidence and involve them in decisions.'),
    gettext_noop('Responding too slowly, being excessively cautious or spending too much time on minor details.'),
    gettext_noop('Turns ideas into practical actions and plans. Brings efficiency, planning and organisation to the team.'),
    gettext_noop('May delay delivery through too much planning and preparation, and may find it difficult to adapt plans when requirements or priorities change.'),
    gettext_noop('May prefer concrete discussions about how ideas will be turned into actions.'),
    gettext_noop('Be specific, present a clear plan and describe the actions, responsibilities and practical next steps.'),
    gettext_noop('Discussing strategy without a practical plan, changing direction after work has started or setting unrealistic timelines.'),
    gettext_noop("Considers other people's needs and feelings. Brings cohesion and a sense of belonging to the team."),
    gettext_noop('May try too hard to please others, find it difficult to say no or set realistic boundaries, and may be less comfortable working independently.'),
    gettext_noop('May pay close attention to relationships, inclusion and how other people are feeling.'),
    gettext_noop('Show consideration, recognise individual needs and offer sincere appreciation and support.'),
    gettext_noop('Ignoring relationship concerns, communicating impersonally or placing excessive demands on people who are already under strain.'),
    gettext_noop('Considers alternatives and takes a critical view of ideas and plans. Brings objectivity and critical analysis to the team.'),
    gettext_noop('May spend so much time analysing and evaluating that decisions are delayed or opportunities pass. May appear overly negative or reluctant to accept other perspectives.'),
    gettext_noop('May focus on facts, evidence, sources and the reliability of available information.'),
    gettext_noop('Be factual and well prepared, provide sufficient detail and allow time to examine or verify important information.'),
    gettext_noop('Making unsupported claims, appearing careless or disorganised, withholding relevant information or setting unrealistic deadlines.'),
    gettext_noop('Looks for inaccuracies and shortcomings and focuses on delivering what was promised. Brings quality awareness and attention to detail to the team.'),
    gettext_noop('May devote too much time to minor details, overwork to maintain standards or follow rules and procedures so closely that delivery becomes less flexible.'),
    gettext_noop('May communicate carefully and methodically and prefer time to consider information before responding.'),
    gettext_noop('Be calm and systematic, explain the reasons for changes and be clear about deadlines, safety and follow-up.'),
    gettext_noop('Leaving deadlines unclear, demanding immediate answers or using a forceful approach without explaining why.'),
    gettext_noop('Builds, develops and uses networks and other useful resources. Brings new contacts and connections to the team.'),
    gettext_noop('May spend too much time interacting and networking at the expense of other goals, or involve others before the process is sufficiently clear.'),
    gettext_noop('May communicate in a friendly and relationship-focused way and place value on personal connection.'),
    gettext_noop('Explain what you want clearly, allow time for conversation, show appreciation and ask about their perspective.'),
    gettext_noop('Taking over the conversation, withholding information, showing little engagement or using a cold or dismissive tone.'),
)


CHART_CENTER = 200

CHART_OUTER_RADIUS = 148
CHART_OUTER_RING_INNER_RADIUS = 128

CHART_SLICE_OUTER_RADIUS = 128
CHART_SLICE_INNER_RADIUS = 70

CHART_RESULT_MAX_RADIUS = 54

TEAM_STYLE_CONFIG = [
    {
        "key": "catalyst",
        "source_names": ("catalyst", "katalysator"),
        "title": "Catalyst",
        "quadrant_key": "explore",
        "quadrant_label": "Explore",
        "angle": -112.5,
        "label_x": 100,
        "label_y": 34,
        "label_anchor": "middle",
        "contribution": (
            "Looks for creative and innovative solutions and ideas. "
            "Brings new insight and new approaches to the team."
        ),
        "possible_overuse": (
            "May dismiss established approaches too quickly, overcomplicate "
            "issues or develop solutions that are more complex than necessary."
        ),
        "communication_tendency": (
            "May communicate spontaneously and move quickly between ideas."
        ),
        "build_trust": (
            "Show genuine interest, allow room for creativity and ask "
            "questions that help develop the idea."
        ),
        "avoid": (
            "Rejecting ideas before exploring them, or moving immediately "
            "into detailed facts and restrictions."
        ),
    },
    {
        "key": "director",
        "source_names": ("director", "leader", "ledare"),
        "title": "Director",
        "quadrant_key": "lead",
        "quadrant_label": "Lead",
        "angle": -67.5,
        "label_x": 260,
        "label_y": 34,
        "label_anchor": "middle",
        "contribution": (
            "Coordinates the group, clarifies needs and goals, and delegates "
            "accordingly. Brings clarity and decisiveness to the team."
        ),
        "possible_overuse": (
            "May become overly directive, move ahead too quickly or pursue "
            "their own agenda without giving enough space to other views."
        ),
        "communication_tendency": (
            "May focus on tasks, direction and strategy and can sometimes "
            "appear relatively businesslike or distant."
        ),
        "build_trust": (
            "Be clear, rational and businesslike. Focus on the task, expected "
            "outcomes and areas of responsibility."
        ),
        "avoid": (
            "Losing focus on the task, becoming overly personal or failing "
            "to deliver what has been agreed."
        ),
    },
    {
        "key": "energiser",
        "source_names": ("energiser", "energizer", "motivator"),
        "title": "Energiser",
        "quadrant_key": "lead",
        "quadrant_label": "Lead",
        "angle": -22.5,
        "label_x": 332,
        "label_y": 122,
        "label_anchor": "end",
        "contribution": (
            "Gets things done and drives the team forward. Brings energy and "
            "a sense of motivation to the team."
        ),
        "possible_overuse": (
            "May weaken focus by pursuing too many things at once or changing "
            "direction quickly. Can appear forceful or impatient with people "
            "who work at a slower pace."
        ),
        "communication_tendency": (
            "May communicate quickly, directly and with a strong sense of pace."
        ),
        "build_trust": (
            "Maintain momentum, focus on the most important details, show "
            "confidence and involve them in decisions."
        ),
        "avoid": (
            "Responding too slowly, being excessively cautious or spending "
            "too much time on minor details."
        ),
    },
    {
        "key": "architect",
        "source_names": ("architect", "arkitekt"),
        "title": "Architect",
        "quadrant_key": "deliver",
        "quadrant_label": "Deliver",
        "angle": 22.5,
        "label_x": 332,
        "label_y": 248,
        "label_anchor": "end",
        "contribution": (
            "Turns ideas into practical actions and plans. Brings efficiency, "
            "planning and organisation to the team."
        ),
        "possible_overuse": (
            "May delay delivery through too much planning and preparation, "
            "and may find it difficult to adapt plans when requirements or "
            "priorities change."
        ),
        "communication_tendency": (
            "May prefer concrete discussions about how ideas will be turned "
            "into actions."
        ),
        "build_trust": (
            "Be specific, present a clear plan and describe the actions, "
            "responsibilities and practical next steps."
        ),
        "avoid": (
            "Discussing strategy without a practical plan, changing direction "
            "after work has started or setting unrealistic timelines."
        ),
    },
    {
        "key": "harmoniser",
        "source_names": ("harmoniser", "harmonizer", "harmoniserare"),
        "title": "Harmoniser",
        "quadrant_key": "deliver",
        "quadrant_label": "Deliver",
        "angle": 67.5,
        "label_x": 260,
        "label_y": 336,
        "label_anchor": "middle",
        "contribution": (
            "Considers other people's needs and feelings. Brings cohesion and "
            "a sense of belonging to the team."
        ),
        "possible_overuse": (
            "May try too hard to please others, find it difficult to say no "
            "or set realistic boundaries, and may be less comfortable working "
            "independently."
        ),
        "communication_tendency": (
            "May pay close attention to relationships, inclusion and how "
            "other people are feeling."
        ),
        "build_trust": (
            "Show consideration, recognise individual needs and offer sincere "
            "appreciation and support."
        ),
        "avoid": (
            "Ignoring relationship concerns, communicating impersonally or "
            "placing excessive demands on people who are already under strain."
        ),
    },
    {
        "key": "analyst",
        "source_names": ("analyst", "analytiker"),
        "title": "Analyst",
        "quadrant_key": "review",
        "quadrant_label": "Critically review",
        "angle": 112.5,
        "label_x": 100,
        "label_y": 336,
        "label_anchor": "middle",
        "contribution": (
            "Considers alternatives and takes a critical view of ideas and "
            "plans. Brings objectivity and critical analysis to the team."
        ),
        "possible_overuse": (
            "May spend so much time analysing and evaluating that decisions "
            "are delayed or opportunities pass. May appear overly negative or "
            "reluctant to accept other perspectives."
        ),
        "communication_tendency": (
            "May focus on facts, evidence, sources and the reliability of "
            "available information."
        ),
        "build_trust": (
            "Be factual and well prepared, provide sufficient detail and "
            "allow time to examine or verify important information."
        ),
        "avoid": (
            "Making unsupported claims, appearing careless or disorganised, "
            "withholding relevant information or setting unrealistic deadlines."
        ),
    },
    {
        "key": "auditor",
        "source_names": ("auditor", "reviewer", "granskare"),
        "title": "Auditor",
        "quadrant_key": "review",
        "quadrant_label": "Critically review",
        "angle": 157.5,
        "label_x": 28,
        "label_y": 248,
        "label_anchor": "start",
        "contribution": (
            "Looks for inaccuracies and shortcomings and focuses on delivering "
            "what was promised. Brings quality awareness and attention to "
            "detail to the team."
        ),
        "possible_overuse": (
            "May devote too much time to minor details, overwork to maintain "
            "standards or follow rules and procedures so closely that delivery "
            "becomes less flexible."
        ),
        "communication_tendency": (
            "May communicate carefully and methodically and prefer time to "
            "consider information before responding."
        ),
        "build_trust": (
            "Be calm and systematic, explain the reasons for changes and be "
            "clear about deadlines, safety and follow-up."
        ),
        "avoid": (
            "Leaving deadlines unclear, demanding immediate answers or using "
            "a forceful approach without explaining why."
        ),
    },
    {
        "key": "connector",
        "source_names": ("connector", "sammanhållare", "sammanhallare"),
        "title": "Connector",
        "quadrant_key": "explore",
        "quadrant_label": "Explore",
        "angle": 202.5,
        "label_x": 28,
        "label_y": 122,
        "label_anchor": "start",
        "contribution": (
            "Builds, develops and uses networks and other useful resources. "
            "Brings new contacts and connections to the team."
        ),
        "possible_overuse": (
            "May spend too much time interacting and networking at the expense "
            "of other goals, or involve others before the process is "
            "sufficiently clear."
        ),
        "communication_tendency": (
            "May communicate in a friendly and relationship-focused way and "
            "place value on personal connection."
        ),
        "build_trust": (
            "Explain what you want clearly, allow time for conversation, show "
            "appreciation and ask about their perspective."
        ),
        "avoid": (
            "Taking over the conversation, withholding information, showing "
            "little engagement or using a cold or dismissive tone."
        ),
    },
]


def _team_style_guidance_heading(style_key, kind):
    language = (get_language() or "en").lower().split("-", 1)[0]
    headings = {
        "sv": {
            "catalyst": ("Katalysatorns styrkor", "Katalysatorns begränsningar"),
            "director": ("Ledarens styrkor", "Ledarens begränsningar"),
            "energiser": ("Motivatorns styrkor", "Motivatorns begränsningar"),
            "architect": ("Arkitektens styrkor", "Arkitektens begränsningar"),
            "harmoniser": ("Harmoniserarens styrkor", "Harmoniserarens begränsningar"),
            "analyst": ("Analytikerns styrkor", "Analytikerns begränsningar"),
            "auditor": ("Granskarens styrkor", "Granskarens begränsningar"),
            "connector": ("Sammanhållarens styrkor", "Sammanhållarens begränsningar"),
        },
        "en": {
            "catalyst": ("Catalyst's strengths", "Catalyst's limitations"),
            "director": ("Director's strengths", "Director's limitations"),
            "energiser": ("Energiser's strengths", "Energiser's limitations"),
            "architect": ("Architect's strengths", "Architect's limitations"),
            "harmoniser": ("Harmoniser's strengths", "Harmoniser's limitations"),
            "analyst": ("Analyst's strengths", "Analyst's limitations"),
            "auditor": ("Auditor's strengths", "Auditor's limitations"),
            "connector": ("Connector's strengths", "Connector's limitations"),
        },
    }
    language_headings = headings["sv"] if language == "sv" else headings["en"]
    return language_headings[style_key][0 if kind == "strengths" else 1]


def build_team_style_guidance():
    """Return neutral, localized descriptions for all eight team styles."""
    guidance = []
    for config in TEAM_STYLE_CONFIG:
        title = _(config["title"])
        contribution = _(config["contribution"])
        possible_overuse = _(config["possible_overuse"])
        guidance.append({
            "key": config["key"],
            "quadrant_key": config["quadrant_key"],
            "title": title,
            "strengths_heading": _team_style_guidance_heading(config["key"], "strengths"),
            "limitations_heading": _team_style_guidance_heading(config["key"], "limitations"),
            "strengths_copy": contribution,
            "limitations_copy": possible_overuse,
        })
    return guidance


# All copy below paraphrases only the SOVA report's last two pages. "profile"
# reverses the interaction advice for the candidate's three highest styles;
# "others" is the fixed guidance for all eight styles.
COMMUNICATION_REPORT_COPY = {
    "connector": {
        "profile": {
            "sv": {
                "description": "Du är vänlig och pratsam, skapar nya kontakter och bygger relationer. Du har ofta bra kontroll över omgivningen.",
                "build_trust": "visar tydligt vad de vill, är flexibla och ger dig tid att prata. De visar uppskattning för ditt sällskap, frågar hur du mår och låter dig visa dina känslor.",
                "irritation": "styr eller tar över samtalet, undanhåller information, visar lågt engagemang eller använder en kall eller avfärdande ton.",
            },
            "en": {
                "description": "You are friendly and talkative, make new contacts and build relationships. You often keep a good overview of your surroundings.",
                "build_trust": "clearly state what they want, are flexible and give you time to talk. They show appreciation for your company, ask how you are and let you express your feelings.",
                "irritation": "steer or take over the conversation, withhold information, show little engagement or use a cold or dismissive tone.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen är ofta vänlig och pratsam, skapar nya kontakter och bygger relationer. Hen har ofta bra kontroll över omgivningen.",
                "build_trust": "Visa tydligt vad du vill. Var flexibel och ge personen tid att prata. Visa uppskattning för personens sällskap, fråga hur personen mår och låt hen visa sina känslor.",
                "friction": "Om du styr eller tar över samtalet, undanhåller information, visar lågt engagemang eller använder en kall eller avfärdande ton kan det skapa irritation.",
            },
            "en": {
                "description": "This person is often friendly and talkative, makes new contacts and builds relationships. They often keep a good overview of their surroundings.",
                "build_trust": "Clearly explain what you want. Be flexible and give the person time to talk. Show appreciation for their company, ask how they are and let them express their feelings.",
                "friction": "Irritation may arise if you steer or take over the conversation, withhold information, show little engagement or use a cold or dismissive tone.",
            },
        },
    },
    "catalyst": {
        "profile": {
            "sv": {
                "description": "Du är pratsam och impulsiv, använder gärna händerna när du pratar och blandar lätt in känslor. Du är inte alltid så försiktig med tiden.",
                "build_trust": "visar positivt engagemang, är flexibla och ger dig utrymme för kreativitet. De frågar efter dina åsikter och visar att de uppskattar dina idéer.",
                "irritation": "kritiserar dina idéer utan att vara konstruktiv, fastnar i många detaljer, fakta och teoretiska diskussioner eller inte visar entusiasm för dina idéer.",
            },
            "en": {
                "description": "You are talkative and impulsive, use your hands when speaking and may bring emotions into the conversation. You are not always careful with time.",
                "build_trust": "show positive interest, are flexible and make room for your creativity. They ask for your views and show that they like your ideas.",
                "irritation": "criticise your ideas without being constructive, get caught up in details, facts and theoretical discussions, or show little enthusiasm for your ideas.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen kan vara pratsam och impulsiv, använda händerna mycket när hen pratar och lätt blanda in känslor. Hen är inte alltid så försiktig med tiden.",
                "build_trust": "Visa positivt engagemang. Var flexibel och ge utrymme för kreativitet. Fråga efter personens åsikter och visa att du uppskattar idéerna.",
                "friction": "Du kan skapa irritation om du kritiserar personens idéer utan att vara konstruktiv, fastnar i detaljer, fakta och teoretiska diskussioner eller visar liten entusiasm för idéerna.",
            },
            "en": {
                "description": "This person may be talkative and impulsive, use their hands a lot when speaking and bring emotions into the conversation. They are not always careful with time.",
                "build_trust": "Show positive interest. Be flexible and make room for creativity. Ask for their views and show that you appreciate their ideas.",
                "friction": "You may cause irritation if you criticise their ideas without being constructive, get caught up in details, facts and theory, or show little enthusiasm for their ideas.",
            },
        },
    },
    "director": {
        "profile": {
            "sv": {
                "description": "Du pratar gärna om uppgiften och strategi. Ibland kan du uppfattas som avlägsen eller oberörd när relationer diskuteras.",
                "build_trust": "är tydliga, rationella och affärsmässiga. De tar inte upp personliga saker om du inte själv tar initiativet.",
                "irritation": "inte fokuserar på uppgiften, pratar för mycket om personliga saker eller inte levererar det som efterfrågas.",
            },
            "en": {
                "description": "You talk about the task and enjoy discussing strategy. You may seem distant or unaffected when relationships are discussed.",
                "build_trust": "are clear, rational and businesslike. They avoid personal topics unless you bring them up.",
                "irritation": "do not focus on the task, talk too much about personal matters or fail to deliver what is requested.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen pratar gärna om uppgiften och strategi. Hen kan uppfattas som avlägsen eller oberörd när relationer diskuteras.",
                "build_trust": "Var tydlig, affärsmässig och rationell. Fokusera på uppgiften och ta inte upp personliga saker om personen inte själv tar initiativet.",
                "friction": "Du kan skapa irritation om du tappar fokus på uppgiften, pratar för mycket om personliga saker eller inte levererar det som efterfrågas.",
            },
            "en": {
                "description": "This person talks about the task and enjoys discussing strategy. They may seem distant or unaffected when relationships are discussed.",
                "build_trust": "Be clear, businesslike and rational. Focus on the task and avoid personal topics unless the person brings them up.",
                "friction": "You may cause irritation if you lose focus on the task, talk too much about personal matters or fail to deliver what is requested.",
            },
        },
    },
    "energiser": {
        "profile": {
            "sv": {
                "description": "Du pratar snabbt, gör ett starkt första intryck och kan vara otålig. Du är ärlig och försöker gärna kontrollera situationen.",
                "build_trust": "håller ett högt tempo och fokuserar på de viktigaste detaljerna. De visar självförtroende, låter dig vara delaktig i beslut och respekterar din tid.",
                "irritation": "inte reagerar tillräckligt snabbt, talar långsamt eller försiktigt, pratar om obetydliga saker eller verkar tankspridda.",
            },
            "en": {
                "description": "You speak quickly, make a strong first impression and can be impatient. You are honest and may try to control the situation.",
                "build_trust": "keep up a fast pace and focus on the most important details. They show confidence, involve you in decisions and respect your time.",
                "irritation": "do not respond quickly enough, speak slowly or cautiously, talk about unimportant things or seem absent-minded.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen pratar snabbt, gör ett starkt första intryck och kan vara otålig. Hen är ärlig och försöker gärna kontrollera situationen.",
                "build_trust": "Håll ett högt tempo och fokusera på de viktigaste detaljerna. Visa självförtroende, låt personen vara delaktig i beslut och respektera personens tid. Var snabb och effektiv.",
                "friction": "Du kan skapa irritation om du inte reagerar tillräckligt snabbt, talar långsamt eller försiktigt, pratar om obetydliga saker eller verkar tankspridd.",
            },
            "en": {
                "description": "This person speaks quickly, makes a strong first impression and can be impatient. They are honest and may try to control the situation.",
                "build_trust": "Keep up a fast pace and focus on the most important details. Show confidence, involve them in decisions and respect their time. Be quick and efficient.",
                "friction": "You may cause irritation if you do not respond quickly enough, speak slowly or cautiously, talk about unimportant things or seem absent-minded.",
            },
        },
    },
    "architect": {
        "profile": {
            "sv": {
                "description": "Du är konkret och handlingsinriktad, frågar hur ni ska gå vidare, delar upp stora strategier och agerar. Du arbetar gärna självständigt utan att behöva leda andra.",
                "build_trust": "är specifika och visar hur arbetet ska gå till. De har en tydlig plan, pratar om sådant som påverkar gruppen och låter dig ta över när det behövs.",
                "irritation": "pratar för mycket strategi utan en plan, ändrar kurs efter att arbetet har påbörjats, ändrar villkoren för snabbt eller har orealistiska tidsramar.",
            },
            "en": {
                "description": "You are practical and action-oriented, ask how to move forward, break strategies down and act. You work independently without needing to lead others.",
                "build_trust": "are specific and show how the work will proceed. They have a clear plan, discuss what affects the group and let you take the lead when appropriate.",
                "irritation": "talk too much strategy without a plan, change course after work has started, change conditions too quickly or set unrealistic timeframes.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen är konkret och handlingsinriktad, frågar hur ni ska gå vidare och delar upp stora strategier i handling. Hen arbetar gärna självständigt och behöver inte leda andra.",
                "build_trust": "Var specifik och visa hur arbetet ska gå till. Ha en tydlig plan, prata om sådant som påverkar gruppen och ta fram tydliga handlings- och utvecklingsplaner.",
                "friction": "Du kan skapa irritation om du pratar för mycket om strategi utan en plan, ändrar kurs när arbetet har påbörjats, ändrar villkoren för snabbt eller sätter orealistiska tidsramar.",
            },
            "en": {
                "description": "This person is practical and action-oriented, asks how to move forward and turns strategies into action. They work independently and do not need to lead others.",
                "build_trust": "Be specific and show how the work will proceed. Have a clear plan, discuss what affects the group and prepare clear action and development plans.",
                "friction": "You may cause irritation if you talk too much about strategy without a plan, change course after work has started, change conditions too quickly or set unrealistic timeframes.",
            },
        },
    },
    "harmoniser": {
        "profile": {
            "sv": {
                "description": "Du är tålmodig, bryr dig om hur kollegor mår och kommunicerar så att alla känner sig delaktiga. Du fokuserar på att gruppen ska må bra och är ofta omtänksam.",
                "build_trust": "visar att de bryr sig, tänker på individerna i gruppen och visar uppskattning. De fokuserar på lojalitet och är tydliga när något är brådskande.",
                "irritation": "bara fokuserar på uppgiften när relationer skaver, inte engagerar sig personligen, är ovänliga eller föraktfulla eller kräver för mycket av dig när du redan är pressad.",
            },
            "en": {
                "description": "You are patient, care about colleagues and communicate in a way that includes everyone. You focus on the group's wellbeing and are often considerate.",
                "build_trust": "show that they care, consider individuals in the group and show appreciation. They focus on loyalty and make urgency clear.",
                "irritation": "focus only on the task when relationships are strained, avoid personal engagement, act in an unfriendly or contemptuous way, or demand too much when you are already under pressure.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen är tålmodig och omtänksam. Hen bryr sig om hur kollegor mår, vill att alla ska känna sig delaktiga och fokuserar på att gruppen ska må bra.",
                "build_trust": "Visa att du bryr dig om individerna i gruppen. Visa uppskattning och var lojal. Var tydlig när något är brådskande.",
                "friction": "Du kan skapa irritation om du bara fokuserar på uppgiften när relationer skaver, inte visar personligt engagemang, använder en ovänlig eller föraktfull ton eller kräver för mycket av någon som redan är pressad.",
            },
            "en": {
                "description": "This person is patient and considerate. They care about colleagues, want everyone to feel included and focus on the group's wellbeing.",
                "build_trust": "Show that you care about individuals in the group. Show appreciation and be loyal. Make urgency clear.",
                "friction": "You may cause irritation if you focus only on the task when relationships are strained, show no personal engagement, use an unfriendly or contemptuous tone, or demand too much from someone already under pressure.",
            },
        },
    },
    "analyst": {
        "profile": {
            "sv": {
                "description": "Du hänvisar till och frågar om fakta och statistik, är försiktig när tillförlitliga uppgifter saknas och använder gester sparsamt. Du granskar kritiskt och kan vara skeptisk till lovord.",
                "build_trust": "är konkreta och faktainriktade, undviker påträngande personliga frågor, är förberedda och försiktiga och hjälper dig att känna dig trygg i att fatta rätt beslut.",
                "irritation": "är spontana utan att hänvisa till fakta vid viktiga beslut, är vårdslösa eller oorganiserade, översäljer idéer eller ställer orealistiska krav på tidsramar.",
            },
            "en": {
                "description": "You refer to and ask about facts and statistics, are cautious when reliable information is missing and use few gestures. You review things critically and may be sceptical of praise.",
                "build_trust": "are concrete and factual, avoid intrusive personal questions, are prepared and careful, and help you feel confident in making the right decision.",
                "irritation": "act spontaneously without referring to facts for important decisions, are careless or disorganised, oversell ideas or set unrealistic timeframes.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen hänvisar till och frågar om fakta och statistik, är försiktig när tillförlitliga uppgifter saknas och använder gester sparsamt. Hen granskar kritiskt och kan vara skeptisk till lovord.",
                "build_trust": "Var konkret och faktainriktad. Undvik påträngande personliga frågor. Var kreativ när informationen är bekräftad, var förberedd och försiktig och hjälp personen att känna sig trygg i sitt beslut.",
                "friction": "Du kan skapa irritation om du är spontan utan att hänvisa till fakta vid viktiga beslut, är vårdslös eller oorganiserad, översäljer idéer eller ställer orealistiska tidskrav.",
            },
            "en": {
                "description": "This person refers to and asks about facts and statistics, is cautious when reliable information is missing and uses few gestures. They review things critically and may be sceptical of praise.",
                "build_trust": "Be concrete and factual. Avoid intrusive personal questions. Be creative when information is confirmed, be prepared and careful, and help the person feel confident in their decision.",
                "friction": "You may cause irritation if you act spontaneously without referring to facts for important decisions, are careless or disorganised, oversell ideas, or set unrealistic timeframes.",
            },
        },
    },
    "auditor": {
        "profile": {
            "sv": {
                "description": "Du är tålmodig och lättsam, slutför det du har påbörjat och presenterar information systematiskt. Du kan vara tillbakadragen, försiktig och metodisk.",
                "build_trust": "skapar en vänlig miljö, är lugna och försiktiga och presenterar information systematiskt. De förklarar skälen till ändringar, visar uppskattning och fokuserar på säkerhet och uppföljning.",
                "irritation": "är otydliga med tidsfrister, inte engagerar sig personligen, är dominanta eller krävande utan att förklara varför eller kräver snabba svar.",
            },
            "en": {
                "description": "You are patient and easy-going, finish what you start and present information systematically. You may be reserved, careful and methodical.",
                "build_trust": "create a friendly environment, are calm and careful, and present information systematically. They explain changes, show appreciation and focus on safety and follow-up.",
                "irritation": "are unclear about deadlines, avoid personal engagement, act dominantly or demandingly without explaining why, or demand quick answers.",
            },
        },
        "others": {
            "sv": {
                "description": "Personen är tålmodig och lättsam, slutför det hen har påbörjat och presenterar information systematiskt. Hen kan vara tillbakadragen, försiktig och metodisk.",
                "build_trust": "Skapa en vänlig miljö och var lugn och försiktig. Presentera information systematiskt. Förklara skäl och fördelar om ändringar behövs, visa uppskattning och fokusera på säkerhet och uppföljning. Var tydlig när något är brådskande.",
                "friction": "Du kan skapa irritation om du är otydlig med tidsfrister, inte visar personligt engagemang, är dominant eller krävande utan att förklara varför eller kräver snabba svar.",
            },
            "en": {
                "description": "This person is patient and easy-going, finishes what they start and presents information systematically. They may be reserved, careful and methodical.",
                "build_trust": "Create a friendly environment and be calm and careful. Present information systematically. Explain the reasons and benefits for changes, show appreciation and focus on safety and follow-up. Make urgency clear.",
                "friction": "You may cause irritation if you are unclear about deadlines, show no personal engagement, act dominantly or demandingly without explaining why, or demand quick answers.",
            },
        },
    },
}


def _normalise_name(value):
    return " ".join(
        str(value or "")
        .strip()
        .lower()
        .replace("_", " ")
        .split()
    )


def _coerce_float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _coerce_int(value):
    try:
        return int(round(float(value))) if value is not None else None
    except (TypeError, ValueError):
        return None


def _get_team_style_values(item):
    """
    Read Sova's five-point STIVE result for a team style.

    Live payloads contain both stive and stive_rounded. Historical imports may
    expose the same five-point value as score. STEN is deliberately not used
    as a fallback because Talena should not convert between the scales.
    """
    if not item:
        return {
            "raw_value": None,
            "display_value": None,
        }

    raw_value = _coerce_float(item.get("stive"))
    display_value = _coerce_int(item.get("stive_rounded"))

    is_historical_team_style = (
        item.get("category") == "team_style"
        or item.get("source") == "historical_import"
    )

    if raw_value is None and is_historical_team_style:
        raw_value = _coerce_float(item.get("score"))

    if display_value is None and raw_value is not None:
        display_value = int(round(raw_value))

    if raw_value is None and display_value is not None:
        raw_value = float(display_value)

    if raw_value is not None:
        raw_value = max(1.0, min(5.0, raw_value))

    if display_value is not None:
        display_value = max(1, min(5, display_value))

    return {
        "raw_value": raw_value,
        "display_value": display_value,
    }


def _chart_point(angle, radius):
    radians = math.radians(angle)

    return {
        "x": round(
            CHART_CENTER + math.cos(radians) * radius,
            1,
        ),
        "y": round(
            CHART_CENTER + math.sin(radians) * radius,
            1,
        ),
    }


def _polar_to_cartesian(angle_degrees, radius):
    radians = math.radians(angle_degrees)

    return {
        "x": round(
            CHART_CENTER + math.cos(radians) * radius,
            1,
        ),
        "y": round(
            CHART_CENTER + math.sin(radians) * radius,
            1,
        ),
    }


def _describe_sector(start_angle, end_angle, outer_radius, inner_radius=0):
    outer_start = _polar_to_cartesian(start_angle, outer_radius)
    outer_end = _polar_to_cartesian(end_angle, outer_radius)

    large_arc_flag = 1 if abs(end_angle - start_angle) > 180 else 0

    if inner_radius <= 0:
        return (
            f"M {CHART_CENTER} {CHART_CENTER} "
            f"L {outer_start['x']} {outer_start['y']} "
            f"A {outer_radius} {outer_radius} 0 {large_arc_flag} 1 "
            f"{outer_end['x']} {outer_end['y']} Z"
        )

    inner_end = _polar_to_cartesian(end_angle, inner_radius)
    inner_start = _polar_to_cartesian(start_angle, inner_radius)

    return (
        f"M {outer_start['x']} {outer_start['y']} "
        f"A {outer_radius} {outer_radius} 0 {large_arc_flag} 1 "
        f"{outer_end['x']} {outer_end['y']} "
        f"L {inner_end['x']} {inner_end['y']} "
        f"A {inner_radius} {inner_radius} 0 {large_arc_flag} 0 "
        f"{inner_start['x']} {inner_start['y']} Z"
    )

def _build_team_style_relevance(display_value):
    """
    Determine how strongly the practical guidance should be applied.

    Sova provides fixed guidance for each team style, rather than separate
    low-, middle- and high-score interpretations. The STIVE result therefore
    controls how the source guidance is presented, not its content.
    """
    if display_value is None:
        return {
            "key": "unavailable",
            "label": None,
            "show_guidance": False,
            "guidance_intro": None,
        }

    if display_value >= 4:
        return {
            "key": "prominent",
            "label": _("Prominent style"),
            "show_guidance": True,
            "guidance_intro": _(
                "This is a prominent preference in the candidate's profile. "
                "The guidance below is therefore likely to be particularly "
                "relevant."
            ),
        }

    if display_value == 3:
        return {
            "key": "situational",
            "label": _("Situational style"),
            "show_guidance": True,
            "guidance_intro": _(
                "This preference is around the middle of the scale. "
                "The guidance may be relevant depending on the situation "
                "and team context."
            ),
        }

    return {
        "key": "less_likely",
        "label": _("Less likely style"),
        "show_guidance": True,
        "guidance_intro": _(
            "This is a less prominent preference in the candidate's profile. "
            "The guidance below may therefore be less characteristic of their "
            "usual approach, but can still be relevant in certain situations."
        ),
    }


def _build_candidate_team_style_svg(chart_styles, svg_id_prefix="team-style-wheel"):
    """Use the exact Leadership flower renderer for the candidate Team report.

    SOVA STIVE scores and the separately ranked interpretation list remain
    untouched. The legacy Chart.js chart remains available to other team views.
    """
    from apps.reports.services.leadership_report import _build_leadership_chart_svg

    styles_by_key = {style["key"]: style for style in chart_styles}
    # Pair the two team styles that belong to each compass quadrant.  The
    # source config starts at Catalyst but Connector completes the upper-left
    # quadrant, so the display order intentionally differs from the source
    # data order without changing data, ranking or assessment interpretation.
    groups = (
        ("connector", "catalyst"),        # Explore / Utforska
        ("director", "energiser"),        # Lead / Leda
        ("architect", "harmoniser"),      # Deliver / Leverera
        ("analyst", "auditor"),           # Critically review / Kritiskt granska
    )
    quadrants = []
    scores_by_key = {}
    source_keys = []

    for keys in groups:
        group_styles = [styles_by_key[key] for key in keys]
        quadrants.append({
            "title": group_styles[0]["quadrant_label"],
            "competencies": [{"title": style["title"]} for style in group_styles],
        })
        for style in group_styles:
            key = style["key"]
            source_keys.append(key)
            if style["available"]:
                scores_by_key[key] = (
                    style["raw_value"], style["display_value"]
                )

    spoken_scores = "; ".join(
        f'{style["title"]}: {style["display_value"]} / 5'
        for keys in groups
        for key in keys
        for style in [styles_by_key[key]]
        if style["available"]
    )
    content = {
        "chart_intro": {
            "title": _("Team role profile chart"),
            "body": spoken_scores,
        },
        "quadrants": quadrants,
    }
    return _build_leadership_chart_svg(
        content,
        scores_by_key,
        "",
        source_keys=source_keys,
        svg_id_prefix=svg_id_prefix,
        svg_extra_class="team-style-flower__wheel team-summary-wheel-svg",
        sova_quadrant_layout=True,
        prominent_quadrant_separators=True,
        team_style_quadrant_labels=True,
        team_style_pie_slices=True,
        chart_radius=289,
        team_summary_chart=True,
    )


def build_team_style_profile(personality_competencies, *, svg_id_prefix="team-style-wheel"):
    """
    Build Talena's team-style presentation from Sova personality results.

    Psychometric handling:
    - Raw STIVE (1-5) shapes the radar chart and determines display order.
    - Rounded STIVE (1-5) is the value shown in the interface.
    - No conversion from STEN is performed.
    """
    competency_lookup = {}

    for item in personality_competencies or []:
        name = _normalise_name(
            item.get("competency") or item.get("name")
        )

        if name:
            competency_lookup[name] = item

    chart_styles = []

    for config_index, config in enumerate(TEAM_STYLE_CONFIG):
        config = {
            **config,
            "title": _(config["title"]),
            "quadrant_label": _(config["quadrant_label"]),
            "contribution": _(config["contribution"]),
            "possible_overuse": _(config["possible_overuse"]),
            "communication_tendency": _(
                config["communication_tendency"]
            ),
            "build_trust": _(config["build_trust"]),
            "avoid": _(config["avoid"]),
            "communication_report_copy": COMMUNICATION_REPORT_COPY[
                config["key"]
            ],
        }
        config["strengths_heading"] = _team_style_guidance_heading(config["key"], "strengths")
        config["limitations_heading"] = _team_style_guidance_heading(config["key"], "limitations")
        config["strengths_copy"] = config["contribution"]
        config["limitations_copy"] = config["possible_overuse"]
        source = None

        for source_name in config["source_names"]:
            source = competency_lookup.get(
                _normalise_name(source_name)
            )

            if source:
                break

        values = _get_team_style_values(source)
        raw_value = values["raw_value"]
        display_value = values["display_value"]
        available = raw_value is not None and display_value is not None

        relevance = _build_team_style_relevance(
            display_value
        )

        score_radius = (
            CHART_RESULT_MAX_RADIUS * raw_value / 5
            if available
            else 0
        )

        score_point = _chart_point(
            config["angle"],
            score_radius,
        )

        axis_point = _chart_point(
            config["angle"],
            CHART_OUTER_RADIUS,
        )

        start_angle = config["angle"] - 22.5
        end_angle = config["angle"] + 22.5

        outer_ring_path = _describe_sector(
            start_angle=start_angle,
            end_angle=end_angle,
            outer_radius=CHART_OUTER_RADIUS,
            inner_radius=CHART_OUTER_RING_INNER_RADIUS,
        )

        slice_path = _describe_sector(
            start_angle=start_angle,
            end_angle=end_angle,
            outer_radius=CHART_SLICE_OUTER_RADIUS,
            inner_radius=CHART_SLICE_INNER_RADIUS,
        )

        label_point = _polar_to_cartesian(
            config["angle"],
            92,
        )

        chart_styles.append({
            **config,
            "config_index": config_index,
            "relevance": relevance,
            "available": available,
            "raw_value": raw_value,
            "display_value": display_value,
            "chart_x": score_point["x"],
            "chart_y": score_point["y"],
            "axis_x": axis_point["x"],
            "axis_y": axis_point["y"],
            "scale_segments": range(1, 6),
            "source_name": (
                source.get("competency")
                if source
                else None
            ),
            "percentile": (
                source.get("percentile")
                if source
                else None
            ),
            "outer_ring_path": outer_ring_path,
            "slice_path": slice_path,
            "label_center_x": label_point["x"],
            "label_center_y": label_point["y"],
        })

    available_styles = [
        style
        for style in chart_styles
        if style["available"]
    ]

    ranked_styles = sorted(
        available_styles,
        key=lambda style: (
            -style["raw_value"],
            style["config_index"],
        ),
    )
    prominent_styles = [
        style
        for style in ranked_styles
        if style["relevance"]["key"] == "prominent"
    ]
    top_styles = ranked_styles[:3]
    styles_by_key = {style["key"]: style for style in chart_styles}
    communication_report_styles = [
        styles_by_key[key]
        for key in (
            "connector",
            "catalyst",
            "director",
            "energiser",
            "architect",
            "harmoniser",
            "analyst",
            "auditor",
        )
    ]

    polygon_points = " ".join(
        f'{style["chart_x"]},{style["chart_y"]}'
        for style in chart_styles
    )

    rings = []

    for value in range(1, 6):
        radius = round(
            CHART_RESULT_MAX_RADIUS * value / 5,
            1,
        )

        rings.append({
            "value": value,
            "radius": radius,
        })

        chart_labels = [style["title"] for style in chart_styles if style["available"]]
        chart_values = [
            style["display_value"]
            for style in chart_styles
            if style["available"]
        ]
        chart_backgrounds = []
        chart_border_colors = []

        # Talena brand palette, also used by the client-side chart theme.
        # Keep the server-rendered fallback branded so the chart is correct
        # even before the enhancement script has run.
        quadrant_colors = {
            "explore": {
                "bg": "rgba(239, 94, 82, 0.30)",
                "border": "rgba(239, 94, 82, 0.85)",
            },
            "lead": {
                "bg": "rgba(207, 137, 127, 0.30)",
                "border": "rgba(207, 137, 127, 0.85)",
            },
            "deliver": {
                "bg": "rgba(126, 162, 143, 0.30)",
                "border": "rgba(126, 162, 143, 0.85)",
            },
            "review": {
                "bg": "rgba(197, 151, 79, 0.30)",
                "border": "rgba(197, 151, 79, 0.85)",
            },
        }

        for style in chart_styles:
            if not style["available"]:
                continue

            colors = quadrant_colors.get(style["quadrant_key"], {
                "bg": "rgba(239, 94, 82, 0.30)",
                "border": "rgba(239, 94, 82, 0.85)",
            })

            chart_backgrounds.append(colors["bg"])
            chart_border_colors.append(colors["border"])

    return {
        "available": bool(available_styles),
        "complete": len(available_styles) == len(TEAM_STYLE_CONFIG),
        "styles": ranked_styles,
        "prominent_styles": prominent_styles,
        "top_styles": top_styles,
        "communication_report_styles": communication_report_styles,
        "chart_styles": chart_styles,
        "chart_svg": (
            _build_candidate_team_style_svg(chart_styles, svg_id_prefix=svg_id_prefix)
            if available_styles else ""
        ),
        "polygon_points": polygon_points,
        "rings": rings,
        "chart": {
            "labels": chart_labels,
            "values": chart_values,
            "backgrounds": chart_backgrounds,
            "border_colors": chart_border_colors,
        },
    }
