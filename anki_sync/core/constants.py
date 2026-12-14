"""App name, file names, default settings and the built-in profiles."""



NAME = "Anki Sync"


CONFIG_FILE = f"{NAME}.json"


HISTORY_FILE = f"{NAME}_history.json"


WIDTH, HEIGHT = 1200, 780


ICON_PATH = "assets/anki_sync_icon.png"


DEFAULT_CLEANUP_PATTERNS = [
    # removes things like *(Corrected spelling from ...)* and *(Clarified: ...)*
    r"\*?\s*\(\s*(?:corrected|clarified)\b[^()]*\)\s*\*?",
]

DEFAULT_CONFIG = {
    "source_deck": "",
    "target_deck": "Learned",
    "note_type": "Basic",
    "lookup_column": "Japanese",
    "search_field": "",
    "format_mode": "auto",  # "auto", "table", "numbered", or "bullets"
    "sync_mode": "match_and_move",  # "match_and_move" or "add_only"
    "match_mode": "exact",  # "exact" (==) or "includes" (substring)
    "exact_match": True,
    "max_moves": 0,  # 0 = unlimited (move all matches)
    "kana_fallback": True,
    "skip_target_duplicates": True,
    "skip_duplicate_rows": True,
    "furigana_mode": "keep",  # "keep", "bracket" (kanji[kana]), or "plain"
    "reading_mode": "keep",  # "keep" or "kana_only" (romaji/mixed readings -> pure kana)
    "elsewhere_action": "auto",  # word found in another deck: "auto" (move / skip when Add Only), "skip", "create"
    "update_mode": "fill_empty",  # matched notes: "off", "fill_empty" or "overwrite"
    "update_overwrite_fields": "",  # comma-separated field names used by "overwrite"
    "note_type_preset": "Japanese Vocab",  # preset shown in Settings > Note types
    "include_tts": True,  # add Anki text-to-speech to newly created note types
    "add_reverse": False,  # Japanese Vocab / Grammar: also make the reverse card
    "add_reading_card": False,  # Japanese Vocab: also make the listening card
    "grouping_enabled": False,  # related words (same kanji / same sound); off by default
    "group_same_kanji": True,
    "group_same_sound": True,
    "group_to_tags": True,
    "group_to_field": True,
    "group_max_size": 6,
    "group_skip_kanji": "人日大小中上下",  # very common kanji that would link almost everything
    "page_rules": [],  # whole-page sync: [{"match": "grammar", "profile": "Japanese Grammar - Patterns"}]
    "cleanup_enabled": True,  # remove notes matching cleanup_patterns
    "cleanup_patterns": DEFAULT_CLEANUP_PATTERNS,
    "contrast_mode": "both",  # "A vs. B" entries: "both", "words" or "comparison"
    "last_profile": "",  # profile selected when you last closed/saved; first profile is used if empty
    "new_card_tags": "auto_session, from_notion",
    "moved_card_tags": "auto_session, learned_move",
    "field_mapping": {
        "Front": "{japanese}",
        "Back": "{reading}<br>{meaning}<br><i>{notes}</i>"
    },
    "last_markdown": """| **Japanese** | **Reading** | **Meaning** | **Notes** |
| --- | --- | --- | --- |
| 教師 | きょうし (kyoushi) | teacher(s) | Formal / educator |
| 避ける | さける (sakeru) | to avoid / dodge |  |
| 近所 | きんじょ (kinjo) | neighborhood |  |
| 効き目 | ききめ (kikime) | effect / efficacy | *(Corrected spelling from sakime)* |
| 霧 | きり (kiri) | fog / mist |  |
| 運転手 | うんてんしゅ (untenshu) | driver | *(Corrected spelling from guntenshu)* |
| 免許 | めんきょ (menkyo) | license / permit |  |
| 筋肉 | きんにく (kinniku) | muscles | *(Corrected spelling from kinmus)* |
| 部長 | ぶちょう (buchou) | department manager / club president |  |
| 迫る | せまる (semaru) | to approach / draw near / press |  |
| 体験談 | たいけんだん (taikendan) | personal experience / account |  |
| お年玉 | おとしだま (otoshidama) | New Year gift (money) |  |
| 傾向 | けいこう (keikou) | tendency / trend |  |
| 平日 | へいじつ (heijitsu) | weekday(s) | *(Corrected spelling from heijisu)* |
| 危機感 | ききかん (kikikan) | sense of urgency / crisis |  |
| 音を立てる | おとをたてる (oto o tateru) | to make a noise / sound |  |
| 汁物 | しるもの (shirumono) | soup / liquid dish |  |
| 不審 | ふしん (fushin) | suspicious / doubtful / questionable |  |
| 見学 | けんがく (kengaku) | field trip / school visit / observation |  |
| 降りる / 発行される | おりる / はっこうされる | to get off / to be issued | *(Clarified: "issued" is typically 発行される hakkou sareru)* |
| 取得 | しゅとく (shutoku) | acquisition / obtaining (e.g., a license) |  |
| 調理 | ちょうり (chouri) | cooking / food preparation | *(Clarified: cook/person is 料理人 ryourinin or シェフ shefu)* |
| せっかく | sekkaku | taking the trouble / even though (wasted effort) |  |
| 剥奪 | はくだつ (hakudatsu) | deprivation / revocation / stripping | *(Corrected spelling from hakudatsu revok)* |
| 更新 | こうしん (koushin) | renewal / update |  |
| 同士 | どうし (doushi) | fellow / companion / partner | Attaches after nouns (e.g., 友達同士 *tomodachi doushi*) |
| 芸能界 | げいのうかい (geinoukai) | entertainment industry / show business |  |
| 恵まれる | めぐまれる (megumareru) | to be blessed / gifted / fortunate | Passive form of 恵む *megumu* |
| 凶悪 | きょうあく (kyouaku) | heinous / atrocious / brutal |  |
| 良心 | りょうしん (ryoushin) | conscience |  |
| 犯行 | はんこう (hankou) | crime / criminal act |  |
| 自立する | じりつする (jiritsu suru) | to become independent / self-reliant |  |"""
}


BUILTIN_PROFILES = {
    "Japanese - Vocab Table": {
        "meta": {
            "description": "Simple vocabulary table → Basic note type. Best for structured word lists with Japanese, Reading, Meaning, Notes columns.",
            "category": "Japanese",
            "format_hint": "table",
        },
        "format_mode": "table",
        "sync_mode": "match_and_move",
        "source_deck": "",
        "target_deck": "Learned",
        "note_type": "Basic",
        "lookup_column": "Japanese",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": True,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "kana_only",
        "new_card_tags": "from_notion, japanese, vocab",
        "moved_card_tags": "learned_move, japanese, vocab",
        "field_mapping": {
            "Front": "{japanese}",
            "Back": "{reading}<br>{meaning}<br><i>{notes}</i>",
        },
    },
    "Japanese - Numbered Words & Grammar": {
        "meta": {
            "description": "Numbered word/grammar blocks → Basic note type. For in-depth entries with Part of Speech, Nuance, Examples.",
            "category": "Japanese",
            "format_hint": "numbered",
        },
        "format_mode": "numbered",
        "sync_mode": "match_and_move",
        "source_deck": "",
        "target_deck": "Learned",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": True,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "kana_only",
        "new_card_tags": "from_notion, japanese, in_depth",
        "moved_card_tags": "learned_move, japanese, in_depth",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{reading}<br>{summary}<br>{body}",
        },
    },
    "Japanese Vocab - Table": {
        "meta": {
            "description": "Vocabulary table → Japanese Vocab note type. Uses full field set (Expression, Reading, Meaning, Notes, Related, Speech).",
            "category": "Japanese",
            "format_hint": "table",
        },
        "format_mode": "table",
        "sync_mode": "match_and_move",
        "source_deck": "",
        "target_deck": "Learned",
        "note_type": "Japanese Vocab",
        "lookup_column": "Japanese",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": True,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "kana_only",
        "new_card_tags": "from_notion, japanese, vocab",
        "moved_card_tags": "learned_move, japanese, vocab",
        "add_reverse": False,
        "add_reading_card": False,
        "field_mapping": {
            "Expression": "{japanese}", "Reading": "{reading}", "Meaning": "{meaning}",
            "Notes": "{notes}", "Related": "{related}", "Speech": "{speech}",
        },
    },
    "Japanese Vocab - Words & Contrasts": {
        "meta": {
            "description": "Numbered in-depth words → Japanese Vocab note type. Rich fields: Examples, Part of Speech, Nuance, ExampleSpeech.",
            "category": "Japanese",
            "format_hint": "numbered",
        },
        "format_mode": "numbered",
        "sync_mode": "match_and_move",
        "source_deck": "",
        "target_deck": "Learned",
        "note_type": "Japanese Vocab",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": True,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "kana_only",
        "new_card_tags": "from_notion, japanese, in_depth",
        "moved_card_tags": "learned_move, japanese, in_depth",
        "add_reverse": False,
        "add_reading_card": False,
        "field_mapping": {
            "Expression": "{term}", "Reading": "{reading}", "Meaning": "{summary}",
            "Notes": "{part_of_speech}<br>{nuance}", "Examples": "{examples}", "Related": "{related}",
            "Speech": "{speech}", "ExampleSpeech": "{example_speech}",
        },
    },
    "Japanese Grammar - Patterns": {
        "meta": {
            "description": "Grammar patterns → Japanese Grammar note type. Fields: Pattern, Meaning, Structure, Nuance, Examples. No kana fallback.",
            "category": "Japanese",
            "format_hint": "numbered",
        },
        "format_mode": "numbered",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Japanese::Grammar",
        "note_type": "Japanese Grammar",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, japanese, grammar",
        "moved_card_tags": "from_notion, japanese, grammar",
        "add_reverse": False,
        "field_mapping": {
            "Pattern": "{term}", "Meaning": "{summary}", "Structure": "{structure}",
            "Nuance": "{nuance}", "Examples": "{examples}", "ExampleSpeech": "{example_speech}",
        },
    },
    "Japanese - Whole Page": {
        "meta": {
            "description": "Whole Notion page sync. Auto-detects format, routes sections via rules: vocabulary → Table, directly studied → Words & Contrasts, grammar → Patterns.",
            "category": "Japanese",
            "format_hint": "auto",
        },
        "format_mode": "auto",
        "sync_mode": "match_and_move",
        "source_deck": "",
        "target_deck": "Learned",
        "note_type": "Japanese Vocab",
        "lookup_column": "Japanese",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": True,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "kana_only",
        "new_card_tags": "from_notion, japanese",
        "moved_card_tags": "learned_move, japanese",
        "field_mapping": {
            "Expression": "{japanese}", "Reading": "{reading}", "Meaning": "{meaning}",
            "Notes": "{notes}", "Related": "{related}", "Speech": "{speech}",
        },
        "page_rules": [
            {"match": "vocabulary", "profile": "Japanese Vocab - Table"},
            {"match": "directly studied", "profile": "Japanese Vocab - Words & Contrasts"},
            {"match": "grammar", "profile": "Japanese Grammar - Patterns"},
        ],
    },
    "Cybersec - Bullet Notes": {
        "meta": {
            "description": "Bullet-point notes → Basic note type. For cybersecurity or general study notes. Uses Term, Body, Section fields.",
            "category": "Cybersecurity",
            "format_hint": "bullets",
        },
        "format_mode": "bullets",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Cybersecurity",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, cybersec",
        "moved_card_tags": "from_notion, cybersec",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{body}<br><i>{section}</i>",
        },
    },
    "Cybersec - Concepts": {
        "meta": {
            "description": "Concept definitions from 'What I Learned' sections. Structured term → explanation with category/tags.",
            "category": "Cybersecurity",
            "format_hint": "bullets",
        },
        "format_mode": "bullets",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Cybersecurity::Concepts",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, cybersec, concept",
        "moved_card_tags": "from_notion, cybersec, concept",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{body}<br><i>Category: {section}</i>",
        },
    },
    "Cybersec - Commands": {
        "meta": {
            "description": "Command references with syntax, purpose, and examples. Best for 'Commands / Code / Syntax' sections.",
            "category": "Cybersecurity",
            "format_hint": "bullets",
        },
        "format_mode": "bullets",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Cybersecurity::Commands",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, cybersec, command",
        "moved_card_tags": "from_notion, cybersec, command",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{body}<br><code>Syntax: {section}</code>",
        },
    },
    "Cybersec - Exercises": {
        "meta": {
            "description": "Practical exercises with steps and expected outcomes. For 'Practical Exercises' sections.",
            "category": "Cybersecurity",
            "format_hint": "numbered",
        },
        "format_mode": "numbered",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Cybersecurity::Exercises",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, cybersec, exercise",
        "moved_card_tags": "from_notion, cybersec, exercise",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{body}<br><i>Exercise: {section}</i>",
        },
    },
    "Cybersec - Q&A": {
        "meta": {
            "description": "Questions and understanding checks. For 'Questions' and 'My Understanding' sections.",
            "category": "Cybersecurity",
            "format_hint": "bullets",
        },
        "format_mode": "bullets",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Cybersecurity::Q&A",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, cybersec, qa",
        "moved_card_tags": "from_notion, cybersec, qa",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{body}<br><i>Ref: {section}</i>",
        },
    },
    "Cybersec - Planning": {
        "meta": {
            "description": "Next session plans and research topics. For 'Next Session' sections.",
            "category": "Cybersecurity",
            "format_hint": "bullets",
        },
        "format_mode": "bullets",
        "sync_mode": "add_only",
        "source_deck": "",
        "target_deck": "Cybersecurity::Planning",
        "note_type": "Basic",
        "lookup_column": "Term",
        "search_field": "",
        "match_mode": "exact",
        "exact_match": True,
        "max_moves": 0,
        "kana_fallback": False,
        "skip_target_duplicates": True,
        "skip_duplicate_rows": True,
        "furigana_mode": "keep",
        "reading_mode": "keep",
        "new_card_tags": "from_notion, cybersec, planning",
        "moved_card_tags": "from_notion, cybersec, planning",
        "field_mapping": {
            "Front": "{term}",
            "Back": "{body}<br><i>Plan: {section}</i>",
        },
    },
}


# Copies for "focused words win": the in-depth entry replaces the simple table entry.
BUILTIN_PROFILES["Japanese Vocab - Focused Words"] = {
    **BUILTIN_PROFILES["Japanese Vocab - Words & Contrasts"],
    "meta": {
        "description": "Focused in-depth words → Japanese Vocab note type. Overwrites Meaning, Notes, Examples on existing notes. Use after a table sync to enrich entries.",
        "category": "Japanese",
        "format_hint": "numbered",
    },
    "field_mapping": dict(BUILTIN_PROFILES["Japanese Vocab - Words & Contrasts"]["field_mapping"]),
    "update_mode": "overwrite",
    "update_overwrite_fields": "Meaning, Notes, Examples, ExampleSpeech, Related",
}
BUILTIN_PROFILES["Japanese - Whole Page (focused first)"] = {
    **BUILTIN_PROFILES["Japanese - Whole Page"],
    "meta": {
        "description": "Whole page sync with focused words first. Priority: directly studied → Focused Words, grammar → Patterns, vocabulary → Table. In-depth entries win over table entries.",
        "category": "Japanese",
        "format_hint": "auto",
    },
    "field_mapping": dict(BUILTIN_PROFILES["Japanese - Whole Page"]["field_mapping"]),
    # the order of the rules is the priority: a word in several sections is kept in the first one
    "page_rules": [
        {"match": "directly studied", "profile": "Japanese Vocab - Focused Words"},
        {"match": "grammar", "profile": "Japanese Grammar - Patterns"},
        {"match": "vocabulary", "profile": "Japanese Vocab - Table"},
    ],
}

BUILTIN_PROFILES["Cybersec - Whole Page"] = {
    **BUILTIN_PROFILES["Cybersec - Bullet Notes"],
    "meta": {
        "description": "Whole cybersec study page sync. Routes sections to specialized profiles: Concepts, Commands, Exercises, Q&A, Planning.",
        "category": "Cybersecurity",
        "format_hint": "auto",
    },
    "format_mode": "auto",
    "sync_mode": "add_only",
    "page_rules": [
        {"match": "what i learned", "profile": "Cybersec - Concepts"},
        {"match": "commands", "profile": "Cybersec - Commands"},
        {"match": "practical exercises", "profile": "Cybersec - Exercises"},
        {"match": "exercises", "profile": "Cybersec - Exercises"},
        {"match": "my understanding", "profile": "Cybersec - Q&A"},
        {"match": "questions", "profile": "Cybersec - Q&A"},
        {"match": "next session", "profile": "Cybersec - Planning"},
    ],
}
