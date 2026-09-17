#!/usr/bin/env python3
"""Generate a synthetic SMILE study export.

The output is structurally identical to a real platform export and validates
against BEL_ST-Study-Data.schema.json. It is intended for developing and
demonstrating analysis tooling without touching participant data.

The study calendar follows "Scales Schedule v2.xlsx" (WP6), General schedule
sheet: 14 days of baseline, then five intervention weeks with one game module
unlocked in a three day window each week, then a closing week carrying the
acceptance and user experience instruments. Anxiety and depression instruments
alternate fortnightly. ESM prompts follow the Updated ESM Items workbook (the
IRB amendment that supersedes ESM Items FINAL), five per day, and their item
composition mirrors what the platform actually stores.

Game credits follow a running balance: rewards add to it, and the five shop
purchases of the real game (home key, Snare code, EMP parts, Spiro program,
Detego program) charge their fixed prices as CreditsAdjustment-ItemBought
records, each paired with the balance record the game emits. The three story
milestone rewards of the real game (avatar customised, cryptex read, dragon
name discovered) are paid at their checkpoints with their real amounts.

Next to the study export the generator writes the three engagement exports of
the platform for the same cohort: the Companion App task status with scheduled
and completed tasks per sequence, module, category and kind, and the module
status under both of its names. Their counts are derived from the same
decisions that produced the questionnaire responses, so the two datasets agree
with each other the way the real ones do. The Companion App form of UEQ-S is
answered but never scheduled as a task, mirroring the real platform.

Usage:
    generate_synthetic_study.py --profile miskatonic --out FILE.json
    generate_synthetic_study.py --list-profiles
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import random
import uuid

# --------------------------------------------------------------------------
# study calendar
# --------------------------------------------------------------------------

BASELINE_DAYS = 14
INTERVENTION_WEEKS = 5
CLOSING_WEEKS = 1


def week_day(week, day):
    """Absolute study day. week 0 is baseline, weeks 1..6 follow it."""
    if week == 0:
        return day - 1
    return BASELINE_DAYS + (week - 1) * 7 + (day - 1)


def window(week, first_day, last_day):
    return [week_day(week, d) for d in range(first_day, last_day + 1)]


# Instrument availability windows, transcribed from the schedule workbook.
ANXIETY_WINDOWS = [window(0, 1, 3), window(1, 4, 6), window(3, 4, 6), window(5, 4, 6)]
DEPRESSION_WINDOWS = [window(0, 1, 3), window(2, 4, 6), window(4, 4, 6), window(6, 4, 6)]
WELLBEING_WINDOWS = [window(0, 6, 7), window(1, 6, 7), window(3, 6, 7), window(5, 6, 7)]
RESILIENCE_WINDOWS = WELLBEING_WINDOWS
PRIVACY_WINDOWS = [window(0, 1, 2)]
ACCEPTANCE_WINDOWS = [window(6, 2, 6)]
DIARY_WINDOWS = [
    ("baseline", window(0, 2, 4)),
    ("week1", window(1, 4, 6)),
    ("week2", window(2, 4, 6)),
    ("week3", window(3, 4, 6)),
    ("week4", window(4, 4, 6)),
    ("week5", window(5, 4, 6)),
]
MODULE_WINDOWS = {m: window(m, 1, 3) for m in range(1, INTERVENTION_WEEKS + 1)}
LAST_DAY = week_day(6, 7)

# --------------------------------------------------------------------------
# instrument definitions
#
# Item texts and answer options are taken from the real platform export and
# from "Companion App Questions_final.xlsx". Scored items carry an answer
# label together with its numeric value, exactly as the platform stores them.
# --------------------------------------------------------------------------

FREQ4 = [("Not at all", 0), ("Several days", 1),
         ("More than half the days", 2), ("Nearly every day", 3)]
PSWQ_OPTS = [("Never", 0), ("Sometimes", 1), ("Most times", 2), ("Always", 3)]
AGREE5 = [("Strongly Disagree", 1), ("Disagree", 2), ("Neutral", 3),
          ("Agree", 4), ("Strongly Agree", 5)]
WEMWBS_OPTS = [("None of the time", 1), ("Rarely", 2), ("Some of the time", 3),
               ("Often", 4), ("All of the time", 5)]
CYRM_OPTS = [("1 = does not describe me at all", 1), ("2", 2), ("3", 3),
             ("4", 4), ("5 = describes me a lot", 5)]
PRIVACY_OPTS = [("1 = completely disagree", 1), ("2", 2), ("3", 3), ("4", 4),
                ("5 = completely agree", 5)]
AGREE7 = [("Strongly disagree", 1), ("Disagree", 2), ("Somewhat disagree", 3),
          ("Neither agree nor disagree", 4), ("Somewhat agree", 5),
          ("Agree", 6), ("Strongly agree", 7)]

GAD7_ITEMS = [
    "G1.Feeling nervous, anxious, or on edge",
    "G2.Not being able to stop or control worrying",
    "G3.Worrying too much about different things",
    "G4.Trouble relaxing",
    "G5.Being so restless that it is hard to sit still",
    "G6.Becoming easily annoyed or irritable",
    "G7.Feeling afraid, as if something awful might happen",
]
PHQ9_ITEMS = [
    "P1.Little interest or pleasure in doing things",
    "P2.Feeling down, depressed, or hopeless",
    "P3.Trouble falling or staying asleep, or sleeping too much",
    "P4.Feeling tired or having little energy",
    "P5.Poor appetite or overeating",
    "P6.Feeling bad about yourself - or that you are a failure",
    "P7.Trouble concentrating on things",
    "P8.Moving or speaking so slowly that other people could have noticed",
    "P9.Thoughts that you would be better off dead or of hurting yourself",
]
PHQ9A_ITEMS = [
    "1. Feeling down, depressed, irritable, or hopeless?",
    "2. Little interest or pleasure in doing things?",
    "3. Trouble falling asleep, staying asleep, or sleeping too much?",
    "4. Poor appetite, weight loss, or overeating?",
    "5. Feeling tired, or having little energy?",
    "6. Feeling bad about yourself - or feeling that you are a failure?",
    "7. Trouble concentrating on things like school work, reading, or watching TV?",
    "8. Moving or speaking so slowly that other people could have noticed?",
    "9. Thoughts that you would be better off dead, or of hurting yourself?",
]
PSWQC_ITEMS = [
    "1. My worries really bother me.",
    "2. I don't really worry about things.",
    "3. Many things make me worry.",
    "4. I know I shouldn't worry about things, but I just cannot help it.",
    "5. When I am under pressure I worry a lot.",
    "6. I am always worrying about something.",
    "7. I find it easy to stop worrying when I want.",
    "8. When I finish one thing, I start to worry about everything else.",
    "9. I never worry about anything.",
    "10. I have been a worrier all my life.",
    "11. I notice that I have been worrying about things.",
    "12. Once I start worrying, I cannot stop.",
    "13. I worry all the time.",
    "14. I worry about things until they are all done.",
]
PSWQC_REVERSED = {2, 7, 9}
BRS_ITEMS = [
    "1. I tend to bounce back quickly after hard times",
    "2. I have a hard time making it through stressful events.",
    "3. It does not take me long to recover from a stressful event.",
    "4. It is hard for me to snap back when something bad happens.",
    "5. I usually come through difficult times with little trouble.",
    "6. I tend to take a long time to get over set-backs in my life.",
]
BRS_REVERSED = {2, 4, 6}
CYRM12_ITEMS = [
    "1. I have people I look up to.",
    "2. Getting an education is important to me.",
    "3. I know how to behave in different social situations.",
    "4. My family stands by me during difficult times.",
    "5. My friends stand by me during difficult times.",
    "6. I am treated fairly in my community.",
    "7. I have opportunities to show others that I am growing up and can do things by myself.",
    "8. I feel safe when I am with my family.",
    "9. I have opportunities to develop skills that will be useful later in life.",
    "10. I enjoy my family's cultural and family traditions.",
    "11. I think I am doing well in life.",
    "12. I feel I belong at my school.",
]
WEMWBS_ITEMS = [
    "1. I have been feeling optimistic about the future",
    "2. I have been feeling useful",
    "3. I have been feeling relaxed",
    "4. I have been dealing with problems well",
    "5. I have been thinking clearly",
    "6. I have been feeling close to other people",
    "7. I have been able to make up my own mind about things",
]
PRIVACY_ITEMS = [
    "Item 1a: “I am concerned that the information I share in the SMILE game could be misused.”",
    "Item 1b: “I am concerned that the information I share in the SMILE companion app could be misused.”",
    "Item 2a: “I am concerned that others can find private information about me in the SMILE game.”",
    "Item 2b: “I am concerned that others can find private information about me in the SMILE companion app.”",
    "Item 3a: “I am concerned about sharing personal information in the SMILE game, because it could be used in a way I did not foresee.“",
    "Item 3b: “I am concerned about sharing personal information in the SMILE companion app, because it could be used in a way I did not foresee.“",
]

# UTAUT2, adapted for SMILE. 17 items per variant, document order.
UTAUT2_GAME_ITEMS = [
    "Playing the SMILE Game is entertaining.",
    "It is easy for me to become skilful at playing the SMILE Game.",
    "The use of the SMILE Game has become a habit for me.",
    "Learning how to play the SMILE Game is easy for me.",
    "I plan to continue to play the SMILE Game frequently.",
    "I find the SMILE Game easy to play.",
    "I must play the SMILE Game.",
    "The SMILE Game is compatible with other technologies I use.",
    "I intend to continue playing the SMILE Game in the future.",
    "I have the knowledge necessary to play the SMILE Game.",
    "Playing the SMILE Game is enjoyable.",
    "I have the resources necessary to play the SMILE Game.",
    "My interaction with the SMILE Game is clear and understandable.",
    "I can get help from others when I have difficulties playing the SMILE Game.",
    "I am addicted to playing the SMILE Game.",
    "Playing the SMILE Game is fun.",
    "I will always try to play the SMILE Game in my daily life.",
]
UTAUT2_APP_ITEMS = [
    "Using the SMILE Companion App is entertaining.",
    "It is easy for me to become skilful at using the SMILE Companion App.",
    "The use of the SMILE Companion App has become a habit for me.",
    "Learning how to use the SMILE Companion App is easy for me.",
    "I plan to continue to use the SMILE Companion App frequently.",
    "I find the SMILE Companion App easy to use.",
    "I must use the SMILE Companion App.",
    "The SMILE Companion App is compatible with other technologies I use.",
    "I intend to continue using the SMILE Companion App in the future.",
    "I have the knowledge necessary to use the SMILE Companion App.",
    "Using the SMILE Companion App is enjoyable.",
    "I have the resources necessary to use the SMILE Companion App.",
    "My interaction with the SMILE Companion App is clear and understandable.",
    "I can get help from others when I have difficulties using the SMILE Companion App.",
    "I am addicted to using the SMILE Companion App.",
    "Using the SMILE Companion App is fun.",
    "I will always try to use the SMILE Companion App in my daily life.",
]
# Item index (zero based) to UTAUT2 construct, recovered from Venkatesh et al. 2012.
UTAUT2_CONSTRUCT = {
    0: "hedonic", 10: "hedonic", 15: "hedonic",
    1: "effort", 3: "effort", 5: "effort", 12: "effort",
    7: "facilitating", 9: "facilitating", 11: "facilitating", 13: "facilitating",
    2: "habit", 6: "habit", 14: "habit",
    4: "intention", 8: "intention", 16: "intention",
}
UEQS_PAIRS = [
    ("obstructive", "supportive"), ("complicated", "easy"),
    ("inefficient", "efficient"), ("clear", "confusing"),
    ("boring", "exciting"), ("not interesting", "interesting"),
    ("conventional", "inventive"), ("usual", "leading edge"),
]
# The fourth pair is polarity inverted: a low value is the positive end.
UEQS_INVERTED = {3}

DIARY_PROMPTS = {
    "baseline": [
        "1a. Can you tell me about yourself, so I can get an idea of who you are?",
        "1b. How would you describe yourself to someone who is just getting to know you?",
        "2. Can you share what goes through your mind on a regular day, including any persistent negative thoughts or worries?",
        "3. How would you describe your mood and energy levels in recent weeks?",
        "4. Have you noticed any changes affecting your daily life, work or school, family, or friends?",
        "5. How do you usually react in unpleasant and challenging situations?",
        "6. What do you do when you don't feel okay?",
        "7. Is there anything specific that you find really fascinating or intriguing lately?",
        "8. Do you ever feel overwhelmed? What do you do then?",
        "9. Can you think of any recent accomplishments that you are proud of?",
    ],
    "week1": [
        "1. What do you like about the game so far?",
        "2. What don't you like about the game so far?",
        "3. What new things did you learn this week while playing the game?",
        "4. Do you play video games often?",
    ],
    "week2": [
        "1. What new things did you learn this week while playing the game? Did you learn anything new about yourself?",
        "2. What do you tend to do when you don't feel safe in real life?",
        "3. How do you help yourself in a situation where you have to deal with difficult things?",
        "4. Do you prefer to be by yourself in such situations or with others?",
    ],
    "week3": [
        "1. What new things did you learn this week while playing the game?",
        "2. Did you learn anything new about yourself?",
        "3. Where do you think we get our beliefs from?",
        "4. Do you think that such strong beliefs can be changed?",
    ],
    "week4": [
        "1. Do you believe everything you see on television, hear on the radio or see on social media?",
        "2. Do you ever receive some news from somebody that you don't fully believe?",
        "3. How do you react when something like this happens to you?",
        "4. How do you know who you can trust and who not?",
    ],
    "week5": [
        "1. Do you like meeting new people? Why (not)?",
        "2. How would you start a conversation with somebody you have just met?",
        "3. Do you think that meeting new people is hard for anyone?",
        "4. What advice would you give a friend to start a conversation with someone they like?",
    ],
}

# --------------------------------------------------------------------------
# game content, ordered by story checkpoint
#
# Measurement names follow the grammar the game emits. The checkpoint each
# target belongs to is taken from the game's own MetricsForBackend
# configuration, so the activity annotation in the explorer resolves.
# --------------------------------------------------------------------------

# (checkpoint, measurement name, unit, kind)
# kind drives how the value is drawn: see draw_measurement.
GAME_PLAN = {
    1: [
        ("11000", "CreditsAdjustment-AvatarCustomized", "number", "credit:10"),
        ("11100", "SpeedOfApproach-Npc-Seraphina", "ingameTimeTaken", "approach"),
        ("11100", "NumberOfApproach-Npc-Seraphina", "number", "count_small"),
        ("11100", "DurationOfInteraction-Npc-Seraphina", "ingameTimeTaken", "talk"),
        ("11100", "SpeedOfApproach-Npc-Noah", "ingameTimeTaken", "approach"),
        ("11100", "DurationOfInteraction-Npc-Digby", "ingameTimeTaken", "talk"),
        ("11201", "DurationOfInteraction-Location-HomeBase", "ingameTimeTaken", "dwell"),
        ("11301", "NumberOfInteractions-Minigame-UnbeatableTask-PartIndex-0", "number", "count_small"),
        ("11301", "Playtime-Minigame-UnbeatableTask-PartIndex-0", "ingameTimeTaken", "minigame"),
        ("12102", "SpeedOfApproach-Npc-CafeOwner", "ingameTimeTaken", "approach"),
        ("12103", "NumberOfInteractions-CreatureOf-CafeOwner", "number", "count_small"),
        ("12103", "Won-CreatureOf-CafeOwner", "boolean", "win"),
        ("12103", "Playtime-CreatureOf-CafeOwner", "ingameTimeTaken", "minigame"),
        ("12104", "SelectedIndex-Task-CatchTutorialSelectCorrectThought-selection-SelectedThought", "selection", "index"),
        ("12104", "Playtime-Task-CatchTutorialSelectCorrectThought", "ingameTimeTaken", "task"),
        ("12104", "Won-Task-CatchTutorialSelectCorrectThought", "boolean", "win"),
        ("12104", "FeedbackPoints-Task-CatchTutorialSelectCorrectThought", "feedbackPoints", "points4"),
        ("12105", "LookAtDuration-Task-LookAtCafeOwner-CafeOwner", "ingameTimeTaken", "lookat"),
        ("12201", "DurationOfSelection-Task-DataWeaverCreaturesKnowledgeTest-selection-DialogAnswer", "ingameTimeTaken", "decision"),
        ("12201", "CorrectSelection-Task-DataWeaverCreaturesKnowledgeTest-selection-DialogAnswer", "boolean", "correct"),
        ("12202", "Playtime-Minigame-MatchThoughtsFeelingsBehaviour-PartIndex-0", "ingameTimeTaken", "minigame"),
        ("12202", "Won-Minigame-MatchThoughtsFeelingsBehaviour-PartIndex-0", "boolean", "win"),
        ("12202", "FeedbackPoints-Minigame-MatchThoughtsFeelingsBehaviour", "feedbackPoints", "points4"),
        ("13000", "IngameTimestampOfObtaining-Item-DataShard1", "ingameTimestamp", "stamp"),
        ("13100", "SelectedIndex-Task-SolveDataShardTrial-selection-DataShardTrial", "selection", "index"),
        ("13100", "DurationOfSelection-Task-SolveDataShardTrial-selection-DataShardTrial", "ingameTimeTaken", "decision"),
        ("13101", "Playtime-Minigame-Trial1CatchAndSortThoughts-PartIndex-0", "ingameTimeTaken", "minigame"),
        ("13101", "CorrectSelection-Minigame-Trial1CatchAndSortThoughts-PartIndex-0-selection-NegativeThought1", "boolean", "restructure"),
        ("13101", "CorrectSelection-Minigame-Trial1CatchAndSortThoughts-PartIndex-0-selection-NegativeThought4", "boolean", "restructure"),
        ("13101", "CorrectSelection-Minigame-Trial1CatchAndSortThoughts-PartIndex-0-selection-PositiveThought6", "boolean", "restructure"),
        ("13101", "CorrectSelection-Minigame-Trial1CatchAndSortThoughts-PartIndex-0-selection-PositiveThought7", "boolean", "restructure"),
        ("13104", "SelectedIndex-Minigame-Trial2HelpMusician-PartIndex-0-selection-MusiciansThought", "selection", "index"),
        ("13104", "CorrectSelection-Minigame-Trial2HelpMusician-PartIndex-0-selection-MusiciansThought", "boolean", "restructure"),
        ("13104", "FeedbackPoints-Minigame-Trial2HelpMusician", "feedbackPoints", "points4"),
        ("13108", "Playtime-Minigame-Trial3WeighingThoughtsWithDataWeaver-PartIndex-0", "ingameTimeTaken", "minigame"),
        ("14100", "CorrectSelection-Minigame-RewireCircuitBoardActivity-PartIndex-0", "boolean", "restructure"),
        ("14101", "CorrectSelection-Minigame-RewireSecondCircuitBoardActivity-PartIndex-0", "boolean", "restructure"),
        ("14101", "FeedbackPoints-Minigame-RewireSecondCircuitBoardActivity", "feedbackPoints", "points14"),
    ],
    2: [
        ("21000", "Playtime-Minigame-AssambleEmp", "ingameTimeTaken", "minigame"),
        ("21000", "Won-Minigame-AssambleEmp", "boolean", "win"),
        ("21100", "IngameTimestampOfInteraction-Item-Emp", "ingameTimestamp", "stamp"),
        ("21100", "DurationOfInteraction-Item-Emp", "ingameTimeTaken", "talk"),
        ("21201", "Playtime-Task-ReachStarfallDistrict", "ingameTimeTaken", "task"),
        ("21300", "Playtime-Task-ChoosePath2.1CorrectPath", "ingameTimeTaken", "decision"),
        ("21302", "DurationOfSelection-Creature-NatAriser0", "ingameTimeTaken", "decision"),
        ("21302", "SelectedIndex-Creature-NatAriser0", "number", "index6"),
        ("21302", "DurationOfSelection-Creature-NatAriser1", "ingameTimeTaken", "decision"),
        ("21302", "SelectedIndex-Creature-NatAriser1", "number", "index6"),
        ("21302", "DurationOfSelection-Creature-NatAriser2", "ingameTimeTaken", "decision"),
        ("21302", "SelectedIndex-Creature-NatAriser2", "number", "index6"),
        ("21400", "DurationOfSelection-Minigame-DragonBotAttack-PartIndex-0", "ingameTimeTaken", "decision"),
        ("21400", "CorrectSelection-Minigame-DragonBotAttack-PartIndex-0", "boolean", "threat"),
        ("21400", "SelectedIndex-Minigame-DragonBotAttack-PartIndex-0", "selection", "fightflight"),
        ("21400", "FeedbackPoints-Minigame-DragonBotAttack", "feedbackPoints", "points2"),
        ("21501", "CorrectSelection-Minigame-ReprogrammingCore-PartIndex-0", "boolean", "restructure"),
        ("21501", "SelectedIndex-Minigame-ReprogrammingCore-PartIndex-0", "selection", "index"),
        ("21501", "Playtime-Minigame-ReprogrammingCore", "ingameTimeTaken", "minigame"),
        ("22000", "Playtime-Minigame-ObtainCryptex", "ingameTimeTaken", "minigame"),
        ("22000", "Won-Minigame-ObtainCryptex", "boolean", "win"),
        ("22102", "Playtime-Minigame-BreathingExercise", "ingameTimeTaken", "breathing"),
        ("22102", "DurationOfSelection-Minigame-BreathingExercise-PartIndex-0", "ingameTimeTaken", "decision"),
        ("22102", "FeedbackPoints-Minigame-BreathingExercise", "feedbackPoints", "points4"),
        ("22102", "Won-Minigame-BreathingExercise", "boolean", "win"),
        ("23101", "Playtime-Minigame-DetegoCode", "ingameTimeTaken", "minigame"),
        ("23101", "SelectedIndex-Minigame-DetegoCode-PartIndex-0", "selection", "index"),
        ("23101", "CorrectSelection-Minigame-DetegoCode-PartIndex-0", "boolean", "restructure"),
        ("23101", "FeedbackPoints-Minigame-DetegoCode", "feedbackPoints", "points4"),
    ],
    3: [
        ("31000", "IngameTimestampOfInteraction-Item-Emp", "ingameTimestamp", "stamp"),
        ("31000", "NumberOfInteractions-Item-Emp", "number", "count_small"),
        ("31100", "Attempts-Task-AvoidGuardsOutside", "number", "attempts"),
        ("31101", "Playtime-Minigame-WaveHacking", "ingameTimeTaken", "minigame"),
        ("31102", "DurationOfSelection-Task-AvoidGuardsInside-selection-StartSpying-0", "ingameTimeTaken", "dwell"),
        ("31102", "DurationOfSelection-Task-AvoidGuardsInside-selection-StartSpying-1", "ingameTimeTaken", "dwell"),
        ("31102", "DurationOfSelection-Task-AvoidGuardsInside-selection-StartSpying-2", "ingameTimeTaken", "dwell"),
        ("31103", "Playtime-Minigame-HackingOffice", "ingameTimeTaken", "minigame"),
        ("32101", "Playtime-Minigame-MazeRunner", "ingameTimeTaken", "minigame"),
        ("32101", "Attempts-Minigame-MazeRunner", "number", "attempts"),
        ("32103", "Playtime-Minigame-MissingCodeLine", "ingameTimeTaken", "minigame"),
        ("32103", "Attempts-Minigame-MissingCodeLine", "number", "attempts"),
        ("32103", "CorrectSelection-Minigame-MissingCodeLine-PartIndex-0", "boolean", "belief"),
        ("32103", "SelectedIndex-Minigame-MissingCodeLine-PartIndex-0", "selection", "index"),
        ("32103", "FeedbackPoints-Minigame-MissingCodeLine", "feedbackPoints", "points4"),
        ("33100", "DurationOfSelection-Minigame-OfficeFlightFightHide-PartIndex-0", "ingameTimeTaken", "decision"),
        ("33100", "CorrectSelection-Minigame-OfficeFlightFightHide-PartIndex-0", "boolean", "threat"),
        ("33100", "SelectedIndex-Minigame-OfficeFlightFightHide-PartIndex-0", "selection", "fightflight"),
        ("33100", "FeedbackPoints-Minigame-OfficeFlightFightHide", "feedbackPoints", "points2"),
        ("33402", "Playtime-Minigame-OfficeCatchThoughts", "ingameTimeTaken", "minigame"),
        ("33402", "CorrectSelection-Minigame-OfficeCatchThoughts-PartIndex-0", "boolean", "restructure"),
        ("33402", "DurationOfSelection-Minigame-OfficeCatchThoughts-PartIndex-0", "ingameTimeTaken", "decision"),
        ("33402", "FeedbackPoints-Minigame-OfficeCatchThoughts", "feedbackPoints", "points14"),
        ("33500", "Playtime-Task-ReadCryptex", "ingameTimeTaken", "task"),
        ("33500", "CreditsAdjustment-CryptexRead", "number", "credit:10"),
    ],
    4: [
        ("41000", "Playtime-Minigame-LibraryHackingDoor", "ingameTimeTaken", "minigame"),
        ("41101", "Playtime-Task-Level4.1ObserveGuards", "ingameTimeTaken", "dwell"),
        ("41102", "Playtime-Task-LibraryPathDecisionCorrectPath", "ingameTimeTaken", "decision"),
        ("41103", "SelectedIndex-Dialog-ReasonPathChoice", "number", "index"),
        ("41103", "FeedbackPoints-Dialog-ReasonPathChoice", "feedbackPoints", "points4"),
        ("41200", "SelectedIndex-Dialog-MeetingBookkeeper", "number", "index"),
        ("41200", "SelectedIndex-Dialog-MeetingBookkeeperSecond", "number", "index"),
        ("41200", "SelectedIndex-Dialog-MeetingBookkeeperThird", "number", "index"),
        ("41200", "FeedbackPoints-Dialog-MeetingBookkeeperThird", "feedbackPoints", "points4"),
        ("42102", "Attempts-Minigame-DeactivateFirewall", "number", "attempts"),
        ("42200", "CreditsAdjustment-DragonNameDiscovered", "number", "credit:1"),
        ("43100", "Playtime-Task-EscapeLibrary", "ingameTimeTaken", "task"),
        ("43100", "Attempts-Task-EscapeLibrary", "number", "attempts"),
        ("43100", "Playtime-Task-ClueTerminalOne", "ingameTimeTaken", "task"),
        ("43100", "SelectedIndex-Task-ClueTerminalOne", "number", "index"),
        ("43100", "Playtime-Task-ClueTerminalTwo", "ingameTimeTaken", "task"),
        ("43100", "SelectedIndex-Task-ClueTerminalTwo", "number", "index"),
        ("43100", "Playtime-Minigame-BreathingExerciseLibrary", "ingameTimeTaken", "breathing"),
        ("43102", "DurationOfInteraction-Dialog-WhereIsSeraphina", "ingameTimeTaken", "talk"),
        ("43102", "SelectedIndex-Dialog-WhereIsSeraphina", "number", "index"),
    ],
    5: [
        ("51000", "Playtime-Minigame-DataVaultOpenCode", "ingameTimeTaken", "minigame"),
        ("51000", "Attempts-Minigame-DataVaultOpenCode", "number", "attempts"),
        ("51000", "CorrectAttempts-Minigame-DataVaultOpenCode", "number", "count_small"),
        ("51000", "FailedAttempts-Minigame-DataVaultOpenCode", "number", "attempts"),
        ("51400", "SelectedIndex-Dialog-PlayerChoice", "number", "index"),
        ("51400", "FeedbackPoints-Dialog-PlayerChoice", "feedbackPoints", "points4"),
        ("51400", "SelectedIndex-Dialog-ChoiceReason", "number", "index"),
        ("51400", "FeedbackPoints-Dialog-ChoiceReason", "feedbackPoints", "points4"),
        ("51400", "Playtime-Minigame-DetegoCode51000", "ingameTimeTaken", "minigame"),
        ("51400", "CorrectSelection-Minigame-DetegoCode51000-PartIndex-0", "boolean", "restructure"),
        ("51502", "DurationOfSelection-Creature-Seraphina", "ingameTimeTaken", "decision"),
        ("51502", "SelectedIndex-Creature-Seraphina", "number", "index6"),
        ("52100", "Attempts-Task-DataWielderFightSnareCodeRound0", "number", "attempts"),
        ("52100", "CorrectSelection-Task-DataWielderFightSnareCodeRound0", "boolean", "restructure"),
        ("52100", "Attempts-Task-DataWielderFightSnareCodeRound1", "number", "attempts"),
        ("52100", "CorrectSelection-Task-DataWielderFightSnareCodeRound1", "boolean", "restructure"),
        ("52100", "Playtime-Minigame-BreathingExerciseFinalBossFight1-PartIndex-0", "ingameTimeTaken", "breathing"),
        ("52300", "Attempts-Task-DataWielderApproach", "number", "attempts"),
        ("52300", "Playtime-Task-DataWielderApproach", "ingameTimeTaken", "task"),
        ("52300", "CorrectSelection-Task-DataWielderApproach", "boolean", "restructure"),
        ("52302", "Playtime-Minigame-DetegoCode52000", "ingameTimeTaken", "minigame"),
        ("52302", "CorrectSelection-Minigame-DetegoCode52000-PartIndex-0", "boolean", "restructure"),
        ("53100", "SelectedIndex-Dialog-FeelingParty", "number", "index"),
        ("53100", "DurationOfInteraction-Dialog-FeelingParty", "ingameTimeTaken", "talk"),
        ("53100", "FeedbackPoints-Dialog-FeelingParty", "feedbackPoints", "points4"),
        ("53101", "SelectedIndex-Dialog-NPCLaughing", "number", "index"),
        ("53101", "DurationOfInteraction-Dialog-NPCLaughing", "ingameTimeTaken", "talk"),
        ("53102", "DurationOfSelection-Task-RouteToParty", "ingameTimeTaken", "social_decision"),
        ("53102", "FeedbackPoints-Task-RouteToParty", "feedbackPoints", "points4"),
        ("53103", "Playtime-Minigame-DetegoCodeParty", "ingameTimeTaken", "minigame"),
        ("53103", "CorrectSelection-Minigame-DetegoCodeParty-PartIndex-0", "boolean", "restructure"),
        ("54100", "DurationOfSelection-Task-ExploringParty", "ingameTimeTaken", "social_decision"),
        ("54100", "FeedbackPoints-Task-ExploringParty", "feedbackPoints", "points4"),
        ("54101", "SelectedIndex-Dialog-PlayerUncomfortable", "number", "index"),
        ("54101", "DurationOfInteraction-Dialog-PlayerUncomfortable", "ingameTimeTaken", "talk"),
        ("54102", "SelectedIndex-Dialog-UncomfortableConversation", "number", "index"),
        ("54102", "FeedbackPoints-Dialog-UncomfortableConversation", "feedbackPoints", "points4"),
        ("54103", "Playtime-Minigame-DetegoCodeUncomfortableElara", "ingameTimeTaken", "minigame"),
        ("54103", "CorrectSelection-Minigame-DetegoCodeUncomfortableElara-PartIndex-0", "boolean", "restructure"),
        ("54105", "SelectedIndex-Dialog-MakeASpeechRound0", "number", "index"),
        ("54105", "DurationOfInteraction-Dialog-MakeASpeechRound0", "ingameTimeTaken", "social_decision"),
        ("54105", "FeedbackPoints-Dialog-MakeASpeechRound0", "feedbackPoints", "points4"),
        ("54106", "Playtime-Minigame-DetegoCodeAfterSpeechConfident", "ingameTimeTaken", "minigame"),
        ("54106", "CorrectSelection-Minigame-DetegoCodeAfterSpeechConfident-PartIndex-0", "boolean", "restructure"),
    ],
}

# Rewards for played minigames, drawn at random amounts. The three story
# milestone rewards (avatar customised, cryptex read, dragon name discovered)
# are plan entries of kind "credit:<amount>" instead, so they fall at their
# checkpoint with the fixed amount the real game pays.
CREDIT_EVENTS = {
    1: ["MinigamePlayed-MatchThoughtsFeelingsBehaviour",
        "MinigamePlayed-Trial1CatchAndSortThoughts"],
    2: ["MinigamePlayed-BreathingExercise"],
    3: ["MinigamePlayed-MazeRunner", "MinigamePlayed-MissingCodeLine"],
    4: ["MinigamePlayed-DeactivateFirewall", "HomeCustomized"],
    5: ["MinigamePlayed-DataVaultOpenCode", "MinigamePlayed-DetegoCodeParty"],
}

# Shop purchases per module with the prices the real game charges. The names
# are the game's own, including its spelling of the Spiro program.
PURCHASES = {
    1: [("HomeKey", 100.0), ("SnareCode", 10.0), ("EMPPieces", 10.0)],
    2: [("SprioCode", 30.0), ("DetegoProgram", 40.0)],
}
STARTING_CREDITS = 150.0

# Story checkpoint that opens each module, recorded as the first completed
# task of the module's game track in the module status export.
MODULE_OPENING_CHECKPOINT = {1: "10000", 2: "21000", 3: "31000", 4: "41000", 5: "51000"}

# Companion App task kind per clinical instrument, by age group.
CLINICAL_TASK_KINDS = {
    "anxiety": ("gad7", "pswq_c"),
    "depression": ("phq9", "phq9_A"),
    "wellbeing": ("wemwbs", "wemwbs"),
    "resilience": ("brs", "cyrm12"),
}
ACCEPTANCE_TASK_KINDS = {"utaut2_game": "utaut2_game", "utaut2_comp": "utaut2_comp",
                         "ueq_s_game": "ueqs_game"}


def module_of_day(day):
    """Companion App module of a study day: 0 baseline, 1 to 5 game weeks, 6 closing."""
    if day < BASELINE_DAYS:
        return 0
    return min(INTERVENTION_WEEKS + CLOSING_WEEKS, (day - BASELINE_DAYS) // 7 + 1)


def module_window_days(module):
    """First day and the day after the last day of a Companion App module window."""
    if module == 0:
        return 0, BASELINE_DAYS
    first = BASELINE_DAYS + 7 * (module - 1)
    return first, first + 7

# --------------------------------------------------------------------------
# site profiles
# --------------------------------------------------------------------------

MISKATONIC_ROSTER = [
    # name, birth year, gender, lineage flag
    ("Randolph Carter", 2004, "male", False),
    ("Herbert West", 2003, "male", False),
    ("Asenath Waite", 2008, "female", True),
    ("Walter Gilman", 2009, "male", True),
    ("Lavinia Whateley", 2010, "female", True),
    ("Robert Blake", 2005, "male", False),
    ("Erich Zann", 2002, "male", False),
    ("Charles Dexter Ward", 2011, "male", False),
    ("Eliza Orne", 2007, "female", True),
    ("Edward Derby", 2006, "male", True),
    ("Richard Pickman", 2004, "male", False),
    ("Thomas Malone", 2003, "male", False),
    ("Robert Olmstead", 2009, "male", True),
    ("Hester Miller", 2012, "female", False),
    ("Nathaniel Peaslee", 2005, "male", False),
    ("Zadok Allen", 2002, "male", True),
    ("Keziah Mason", 2010, "female", True),
    ("Francis Thurston", 2008, "male", False),
    ("Danforth Ellery", 2006, "other", False),
    ("Wilbur Whateley", 2011, "male", True),
    ("Abigail Marsh", 2007, "female", True),
    ("Barnabas Marsh", 2004, "male", True),
]

HAWKINS_ROSTER = [
    # The risk marker here is direct exposure to the events in the town rather
    # than family lineage. Participants who carry an incident below are left
    # unmarked, because the incident overrides their entry level anyway.
    ("Will Byers", 2012, "male", True),
    ("Eleven Hopper", 2011, "female", True),
    ("Max Mayfield", 2011, "female", False),
    ("Mike Wheeler", 2011, "male", False),
    ("Dustin Henderson", 2011, "male", False),
    ("Lucas Sinclair", 2011, "male", False),
    ("Erica Sinclair", 2014, "female", False),
    ("Nancy Wheeler", 2008, "female", True),
    ("Jonathan Byers", 2008, "male", True),
    ("Steve Harrington", 2007, "male", False),
    ("Robin Buckley", 2007, "female", False),
    ("Eddie Munson", 2006, "male", True),
    ("Chrissy Cunningham", 2007, "female", False),
    ("Barbara Holland", 2008, "female", True),
    ("Fred Benson", 2007, "male", False),
    ("Patrick McKinney", 2008, "male", False),
    ("Jason Carver", 2007, "male", False),
    ("Argyle Reyes", 2006, "male", False),
    ("Suzie Bingham", 2011, "female", False),
    ("Vickie Adams", 2008, "female", False),
    ("Angela Martinez", 2010, "female", False),
    ("Holly Wheeler", 2015, "female", False),
]

UNSEEN_ROSTER = [
    ("Rincewind Vetinari", 2005, "male", False),
    ("Esmerelda Weatherwax", 2003, "female", False),
    ("Gytha Ogg", 2002, "female", False),
    ("Mustrum Ridcully", 2004, "male", False),
    ("Ponder Stibbons", 2008, "male", True),
    ("Eskarina Smith", 2009, "female", False),
    ("Magrat Garlick", 2010, "female", True),
    ("Cheery Littlebottom", 2007, "female", False),
    ("Angua von Uberwald", 2005, "female", True),
    ("Carrot Ironfoundersson", 2003, "male", False),
    ("Sam Vimes", 2002, "male", True),
    ("Sybil Ramkin", 2006, "female", False),
    ("Adora Belle Dearheart", 2004, "female", True),
    ("Moist von Lipwig", 2005, "male", True),
    ("Susan Sto Helit", 2009, "female", True),
    ("Agnes Nitt", 2010, "female", True),
    ("Tiffany Aching", 2012, "female", False),
    ("Nanny Simnel", 2008, "female", False),
    ("Bilious Oh God", 2011, "other", True),
    ("Nobby Nobbs", 2007, "male", True),
    ("Fred Colon", 2006, "male", False),
    ("Cut Me Own Throat Dibbler", 2003, "male", False),
]

PROFILES = {
    "miskatonic": {
        "org_name": "USA-MU",
        "org_country": "United States",
        "org_numeric_id": "31",
        "investigator": "Armitage Henry (Practitioner/practitioner-USA-MU-1)",
        "language": "en",
        "roster": MISKATONIC_ROSTER,
        "start_date": dt.date(2026, 1, 12),
        "seed": 1928,
        # The affected subgroup carries a dread flavoured profile: sleep is
        # poor, threat feels imminent, and social contact is avoided.
        "phenotype": {
            "severity_base": 0.14,      # cohort level shift, Arkham runs anxious
            "anxiety_offset": 0.17,     # worry and anxiety specifically elevated
            "lineage_boost": 0.34,
            "sleep_penalty": 1.7,
            "isolation_gain": 2.1,
            "irritability_gain": 0.9,
            "stress_event_gain": 0.30,
            "responder_rate": 0.68,
            "max_treatment_effect": 0.80,
        },
        # A small number of participants meet something outside the study that
        # their clinicians would want to know about. Their symptom scores jump
        # sharply mid study, the self harm item stops being benign, and the
        # daily data turns over within a day. They stay enrolled, so the change
        # is fully observable.
        "incidents": {
            "Walter Gilman": {"day": week_day(3, 2), "magnitude": 0.62},
            "Robert Blake": {"day": week_day(4, 5), "magnitude": 0.80},
            "Zadok Allen": {"day": week_day(2, 6), "magnitude": 0.55},
        },
    },
    "hawkins": {
        "org_name": "USA-HK",
        "org_country": "United States",
        "org_numeric_id": "33",
        "investigator": "Owens Sam (Practitioner/practitioner-USA-HK-1)",
        "language": "en",
        "roster": HAWKINS_ROSTER,
        "start_date": dt.date(2026, 5, 4),
        "seed": 1986,
        # A trauma shaped cohort. Nights are the worst part, arousal and
        # startle dominate over worry, and withdrawal follows rather than
        # leads. Anxiety sits between the other two sites.
        "phenotype": {
            "severity_base": 0.10,
            "anxiety_offset": 0.12,
            "lineage_boost": 0.36,
            "sleep_penalty": 2.9,       # nightmares, the hallmark of this cohort
            "isolation_gain": 1.6,
            "irritability_gain": 1.5,   # hyperarousal
            "stress_event_gain": 0.38,  # hypervigilance, more events reported
            "responder_rate": 0.60,
            "max_treatment_effect": 0.70,
        },
        "incidents": {
            "Chrissy Cunningham": {"day": week_day(2, 3), "magnitude": 0.72},
            "Fred Benson": {"day": week_day(3, 5), "magnitude": 0.66},
            "Max Mayfield": {"day": week_day(4, 4), "magnitude": 0.84},
        },
    },
    "unseen": {
        "org_name": "GBR-UU",
        "org_country": "United Kingdom",
        "org_numeric_id": "32",
        "investigator": "Ridcully Mustrum (Practitioner/practitioner-GBR-UU-1)",
        "language": "en",
        "roster": UNSEEN_ROSTER,
        "start_date": dt.date(2026, 3, 2),
        "seed": 1983,
        # The affected subgroup here is stressed rather than dread struck:
        # workload and self doubt dominate, sleep suffers less, and social
        # contact is frequent but experienced as draining.
        "phenotype": {
            "severity_base": -0.04,     # less anxious overall than Arkham
            "anxiety_offset": -0.06,
            "lineage_boost": 0.28,
            "sleep_penalty": 0.9,
            "isolation_gain": 0.8,
            "irritability_gain": 2.0,
            "stress_event_gain": 0.42,
            "responder_rate": 0.64,
            "max_treatment_effect": 0.72,
        },
    },
}

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def likert(rng, centre, spread=1.1, lo=1, hi=7):
    return int(round(clamp(rng.gauss(centre, spread), lo, hi)))


def pick_option(options, score):
    """Return the (label, value) pair whose value is closest to score."""
    return min(options, key=lambda o: abs(o[1] - score))


def stamp_local(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f")


def stamp_tz(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S") + ".000+00:00"


def stamp_z(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def stamp_id(moment):
    return moment.strftime("%Y%m%d-%H%M%S")


def stamp_device(moment):
    return moment.strftime("%d/%m/%Y %H:%M")


def source_token(rng):
    return "#" + "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
                         for _ in range(16))


def narrative(text):
    escaped = (text.replace("&", "&amp;").replace("<", "&lt;")
               .replace(">", "&gt;").replace('"', "&quot;"))
    return {"div": f'<div xmlns="http://www.w3.org/1999/xhtml">{escaped}</div>',
            "status": "generated"}


# --------------------------------------------------------------------------
# participant model
# --------------------------------------------------------------------------


class Participant:
    def __init__(self, profile, entry, rng, start_date):
        name, birth_year, gender, lineage = entry
        self.name = name
        self.gender = gender
        self.lineage = lineage
        self.rng = rng
        self.uid = str(uuid.UUID(hashlib.md5(
            (profile["org_name"] + name).encode()).hexdigest()))
        self.session = str(uuid.UUID(hashlib.md5(
            (profile["org_name"] + name + "session").encode()).hexdigest()))
        self.birth_date = dt.date(birth_year, rng.randint(1, 12), rng.randint(1, 28))
        self.age = start_date.year - birth_year
        self.adolescent = self.age < 18
        self.language = profile["language"]

        pheno = profile["phenotype"]
        # Latent severity at entry. Lineage families sit higher, which is the
        # pattern an analyst digging into the data can uncover.
        base = rng.betavariate(2.2, 3.4)
        self.baseline_severity = clamp(
            base + pheno.get("severity_base", 0.0)
            + (pheno["lineage_boost"] if lineage else 0.0)
            + rng.gauss(0, 0.07), 0.0, 1.0)
        # Kept as `severity` because the behavioural models read the entry
        # level rather than the current symptom level.
        self.severity = self.baseline_severity
        self.anxiety_offset = pheno.get("anxiety_offset", 0.0)

        # Responsiveness to the intervention is deliberately independent of
        # entry severity, so a dose response survives adjustment for baseline.
        self.responder = rng.random() < pheno.get("responder_rate", 0.6)
        self.responsiveness = clamp(
            (rng.uniform(0.55, 1.0) if self.responder else rng.uniform(0.0, 0.18))
            + rng.gauss(0, 0.05), 0.0, 1.0)
        self.max_effect = pheno.get("max_treatment_effect", 0.55)

        # Engagement drives compliance and attrition, correlated with severity
        # but not identical to it.
        self.engagement = clamp(0.86 - 0.42 * self.baseline_severity + rng.gauss(0, 0.11),
                                0.15, 0.99)

        # Attrition. Modules 3 and 5 are the psychologically demanding ones.
        self.dropout_module = None
        hazard = {1: 0.01, 2: 0.03, 3: 0.10, 4: 0.05, 5: 0.09}
        for module in range(1, 6):
            risk = hazard[module] * (1.0 + 2.6 * self.baseline_severity)
            if rng.random() < risk:
                self.dropout_module = module
                break

        # Play sessions are decided up front, because the symptom trajectory
        # depends on how much of the game has been completed by a given day.
        self.module_sessions = {}
        self.module_done_day = {}
        for module in range(1, 6):
            if self.dropout_module and module > self.dropout_module:
                break
            win = MODULE_WINDOWS[module]
            sessions = sorted(rng.sample(win, rng.randint(1, min(3, len(win)))))
            self.module_sessions[module] = sessions
            if self.dropout_module != module:
                self.module_done_day[module] = sessions[-1]

        if self.dropout_module:
            game_stop = MODULE_WINDOWS[self.dropout_module][0]
            self.app_stop_day = min(LAST_DAY, game_stop + rng.randint(5, 20))
        else:
            game_stop = LAST_DAY
            self.app_stop_day = LAST_DAY
        self.game_stop_day = game_stop
        self.play_clock = 0.0

        incident = profile.get("incidents", {}).get(self.name)
        self.incident_day = incident["day"] if incident else None
        self.incident_magnitude = incident["magnitude"] if incident else 0.0
        if incident:
            # These participants enter the study unremarkable, which is what
            # makes the mid study deterioration stand out as a discontinuity
            # rather than as a high scorer staying high.
            self.baseline_severity = clamp(rng.uniform(0.10, 0.24), 0.0, 1.0)
            self.severity = self.baseline_severity
            self.responder = True
            self.responsiveness = rng.uniform(0.5, 0.9)
            # These participants stay enrolled to the end, but stop playing
            # shortly after the event.
            self.app_stop_day = LAST_DAY
            self.dropout_module = None
            for module in range(1, 6):
                if MODULE_WINDOWS[module][0] > self.incident_day:
                    self.dropout_module = module
                    break
            if self.dropout_module:
                for module in list(self.module_sessions):
                    if module >= self.dropout_module:
                        self.module_sessions.pop(module, None)
                        self.module_done_day.pop(module, None)
            self.engagement = clamp(self.engagement - 0.18, 0.12, 0.9)

    def dose(self, day):
        """Fraction of the game completed by the given study day."""
        done = sum(1 for d in self.module_done_day.values() if d <= day)
        return done / 5.0

    def symptom_level(self, day, anxiety=False):
        """Current symptom level, entry severity reduced by the treatment dose.

        Responders improve in proportion to how much of the game they
        completed. Non responders and drop outs stay near their entry level,
        which is what makes the dose response visible in the data.
        """
        level = self.baseline_severity
        if anxiety:
            level = clamp(level + self.anxiety_offset, 0.0, 1.0)
        level -= self.responsiveness * self.max_effect * self.dose(day) * level
        if self.in_crisis(day):
            elapsed = day - self.incident_day
            # Sharp onset, then a slow partial settling that stays elevated.
            intensity = 0.62 + 0.38 * math.exp(-elapsed / 22.0)
            level = clamp(level + self.incident_magnitude * intensity, 0.0, 1.0)
        return clamp(level, 0.0, 1.0)

    def in_crisis(self, day):
        return self.incident_day is not None and day >= self.incident_day

    @property
    def completed(self):
        return self.dropout_module is None

    def app_active(self, day):
        return day <= self.app_stop_day

    def compliance(self, day):
        """ESM response probability, decaying over the study."""
        decay = 1.0 - 0.35 * (day / max(1, LAST_DAY))
        return clamp(self.engagement * decay, 0.02, 0.97)


# --------------------------------------------------------------------------
# questionnaire construction
# --------------------------------------------------------------------------


def make_qr(participant, qid, moment, items, rng, seq):
    """Build a FHIR QuestionnaireResponse in the platform's shape."""
    return {
        "_questionnaire": {"extension": [{
            "url": f"http://142.93.161.180:8080/fhir/Questionnaire/{qid}",
            "valueString": qid}]},
        "id": f"{qid}-{stamp_id(moment)}",
        "item": items,
        "meta": {"lastUpdated": stamp_tz(moment),
                 "source": source_token(rng), "versionId": "1"},
        "resourceType": "QuestionnaireResponse",
        "status": "completed",
        "subject": {"display": "ok", "reference": f"Patient/{participant.uid}"},
    }


def scored_items(prefix, texts, options, scores):
    """Administrative header rows plus one scored row per item."""
    items = [
        {"answer": [{"valueString": prefix}, {"valueInteger": 0}],
         "linkId": "0", "text": "questionnaire_start"},
        {"answer": [{"valueString": "ok"}, {"valueInteger": 0}],
         "linkId": "1", "text": "questionnaire_start"},
    ]
    for i, (text, score) in enumerate(zip(texts, scores)):
        label, value = pick_option(options, score)
        items.append({"answer": [{"valueString": label}, {"valueInteger": value}],
                      "linkId": str(i + 2), "text": text})
    return items


def build_clinical(participant, day, moment, kind, occasion, total, rng):
    s = participant.symptom_level(day, anxiety=(kind == "anxiety"))
    lang = participant.language

    if kind == "anxiety":
        if participant.adolescent:
            scores = []
            for i in range(len(PSWQC_ITEMS)):
                target = 0.4 + 2.5 * s + rng.gauss(0, 0.42)
                if (i + 1) in PSWQC_REVERSED:
                    target = 3.0 - target
                scores.append(clamp(target, 0, 3))
            return f"pswq-c-{lang}", scored_items(f"pswq_c_{lang}", PSWQC_ITEMS, PSWQ_OPTS, scores)
        scores = [clamp(0.3 + 2.6 * s + rng.gauss(0, 0.45), 0, 3) for _ in GAD7_ITEMS]
        return f"gad7-{lang}", scored_items(f"gad7_{lang}", GAD7_ITEMS, FREQ4, scores)

    if kind == "depression":
        crisis = participant.in_crisis(day)
        items = PHQ9A_ITEMS if participant.adolescent else PHQ9_ITEMS
        scores = [clamp(0.3 + 2.4 * s + rng.gauss(0, 0.45), 0, 3) for _ in items]
        # The self harm item normally stays low. After an incident it stops
        # being benign, which is the flag a clinician screens for.
        if crisis:
            scores[-1] = clamp(2.0 + rng.gauss(0.6, 0.4), 1, 3)
            # Sleep and concentration go first.
            scores[2] = clamp(scores[2] + 0.8, 0, 3)
            scores[6] = clamp(scores[6] + 0.7, 0, 3)
        else:
            # Outside a crisis this item stays essentially benign, as in real
            # cohorts, so a raised value is genuinely informative.
            scores[-1] = clamp(scores[-1] - 2.3, 0, 1)
        if participant.adolescent:
            return f"phq9-A-{lang}", scored_items(f"phq9_A_{lang}", PHQ9A_ITEMS, FREQ4, scores)
        return f"phq9-{lang}", scored_items(f"phq9_{lang}", PHQ9_ITEMS, FREQ4, scores)

    if kind == "wellbeing":
        scores = [clamp(4.4 - 2.4 * s + rng.gauss(0, 0.6), 1, 5) for _ in WEMWBS_ITEMS]
        return f"wemwbs-{lang}", scored_items(f"wemwbs_{lang}", WEMWBS_ITEMS, WEMWBS_OPTS, scores)

    if kind == "resilience":
        if participant.adolescent:
            scores = [clamp(4.3 - 2.0 * s + rng.gauss(0, 0.6), 1, 5) for _ in CYRM12_ITEMS]
            return f"cyrm12-{lang}", scored_items(f"cyrm12_{lang}", CYRM12_ITEMS, CYRM_OPTS, scores)
        scores = []
        for i in range(len(BRS_ITEMS)):
            target = 4.2 - 2.2 * s + rng.gauss(0, 0.6)
            if (i + 1) in BRS_REVERSED:
                target = 6.0 - target
            scores.append(clamp(target, 1, 5))
        return f"brs-{lang}", scored_items(f"brs_{lang}", BRS_ITEMS, AGREE5, scores)

    raise ValueError(kind)


def build_privacy(participant, rng):
    lang = participant.language
    scores = [clamp(2.4 + 1.6 * participant.severity + rng.gauss(0, 0.9), 1, 5)
              for _ in PRIVACY_ITEMS]
    return f"privacy-{lang}", scored_items(f"privacy_{lang}", PRIVACY_ITEMS, PRIVACY_OPTS, scores)


def build_acceptance(participant, variant, rng):
    """UTAUT2 and UEQ-S. Acceptance tracks engagement, not symptom level."""
    lang = participant.language
    e = participant.engagement
    if variant.startswith("utaut2"):
        texts = UTAUT2_GAME_ITEMS if variant.endswith("game") else UTAUT2_APP_ITEMS
        scores = []
        for i in range(len(texts)):
            construct = UTAUT2_CONSTRUCT[i]
            centre = 2.4 + 4.0 * e
            if construct == "habit":
                centre -= 1.4
            if construct == "effort":
                centre += 0.5
            scores.append(clamp(centre + rng.gauss(0, 0.8), 1, 7))
        return variant, scored_items(f"{variant}_{lang}", texts, AGREE7, scores)

    items = [
        {"answer": [{"valueString": f"ueq_s_{lang}"}, {"valueInteger": 0}],
         "linkId": "0", "text": "questionnaire_start"},
        {"answer": [{"valueString": "ok"}, {"valueInteger": 0}],
         "linkId": "1", "text": "questionnaire_start"},
    ]
    subject = "SMILE game" if variant.endswith("game") else "SMILE companion app"
    for i, (left, right) in enumerate(UEQS_PAIRS):
        value = clamp(round(2.0 + 4.4 * e + rng.gauss(0, 0.9)), 1, 7)
        if i in UEQS_INVERTED:
            value = 8 - value
        items.append({"answer": [{"valueString": f"{left} / {right}"},
                                 {"valueInteger": int(value)}],
                      "linkId": str(i + 2),
                      "text": f"I found the {subject} to be: {left} ... {right}"})
    return variant, items


def build_diary_questionnaire(participant, slot, rng):
    lang = participant.language
    prompts = DIARY_PROMPTS[slot]
    items = [
        {"answer": [{"valueString": f"diary_{slot}_{lang}"}, {"valueInteger": 0}],
         "linkId": "0", "text": "questionnaire_start"},
        {"answer": [{"valueString": "ok"}, {"valueInteger": 0}],
         "linkId": "1", "text": "questionnaire_start"},
    ]
    for i, prompt in enumerate(prompts):
        items.append({"answer": [{"valueString": "ok"}, {"valueInteger": 0}],
                      "linkId": str(i + 2), "text": prompt})
    return f"diary-{slot}-{lang}", items


# --------------------------------------------------------------------------
# ESM construction
# --------------------------------------------------------------------------

# Mood adjectives in the platform's fixed order.
MOOD_POSITIVE = [0, 1, 2, 3]   # happy, enthusiastic, relaxed, content
MOOD_NEGATIVE = [4, 5, 6, 7]   # anxious, irritated, sad, insecure

# The social anxiety add on (AO6) runs in the core beeps of the last two
# intervention weeks, per the Updated ESM Items schedule.
AO6_FIRST_DAY = week_day(4, 1)
AO6_LAST_DAY = week_day(5, 7)


def draw_company(rng):
    """Company for c7_2a or c7_3a, one or two picks of options 1 to 6.

    Select many per the item bank, real exports carry up to two answers.
    Family and friends dominate for a young cohort, partners and unknown
    people are rare.
    """
    opts, weights = [1, 2, 3, 4, 5, 6], [0.5, 3.0, 2.6, 1.4, 0.7, 0.3]
    picks = {rng.choices(opts, weights=weights)[0]}
    if rng.random() < 0.25:
        picks.add(rng.choices(opts, weights=weights)[0])
    return sorted(picks)


def draw_ao1(rng, s):
    """Emotion regulation choice, option index 1 to 6 (Updated ESM Items).

    1 breathing, 2 rumination, 3 talking to others, 4 distraction,
    5 reappraisal, 6 none of the above. Rumination rises with symptom level,
    social sharing and reappraisal fall.
    """
    weights = [
        max(0.9 - 0.3 * s, 0.05),
        max(0.5 + 1.6 * s, 0.05),
        max(0.8 - 0.4 * s, 0.05),
        0.7,
        max(0.8 - 0.5 * s, 0.05),
        max(0.5 + 0.4 * s, 0.05),
    ]
    return rng.choices(range(1, 7), weights=weights)[0]


def build_esm(participant, slot, day, rng, pheno):
    s = participant.symptom_level(day)
    # Mild diurnal shape: mornings flatter, evenings more reflective.
    evening = slot == "esm_evening"
    items = []

    crisis = participant.in_crisis(day)

    if slot == "esm_morning":
        centre = 5.4 - pheno["sleep_penalty"] * s + rng.gauss(0, 0.4)
        if crisis:
            centre -= 1.6  # nights stop working almost immediately
        items.append({"answer": [{"valueInteger": likert(rng, centre)}],
                      "linkId": "m1", "text": ""})
        return items

    for i in range(8):
        if i in MOOD_POSITIVE:
            centre = 5.1 - 2.4 * s
        else:
            centre = 2.1 + 3.0 * s
            if i == 5:  # irritated
                centre = 2.0 + pheno["irritability_gain"] * s
        if evening:
            centre += -0.2 if i in MOOD_POSITIVE else 0.25
        items.append({"answer": [{"valueInteger": likert(rng, centre)}],
                      "linkId": f"c1_{i}", "text": ""})

    location = rng.choices(["1", "2", "3", "4", "5", "6", "7"],
                           weights=[4, 16, 42, 8, 6, 10, 14])[0]
    activity = rng.choices([str(n) for n in range(1, 12)],
                           weights=[6, 14, 16, 8, 4, 18, 8, 7, 9, 4, 6])[0]
    items.append({"answer": [{"valueString": location}], "linkId": "c4", "text": ""})
    items.append({"answer": [{"valueString": activity}], "linkId": "c5", "text": ""})

    alone_p = clamp(0.30 + 0.42 * s + (0.22 if crisis else 0.0), 0.05, 0.95)
    alone = rng.random() < alone_p
    company = "1" if alone else ("2" if rng.random() < 0.8 else "3")
    items.append({"answer": [{"valueString": company}], "linkId": "c7", "text": ""})
    if alone:
        items.append({"answer": [{"valueInteger": likert(rng, 3.0 + 1.6 * s)}],
                      "linkId": "c7_1a", "text": ""})
        items.append({"answer": [{"valueInteger": likert(rng, 1.9 + pheno["isolation_gain"] * s)}],
                      "linkId": "c7_1b", "text": ""})
    else:
        items.append({"answer": [{"valueString": str(n)} for n in draw_company(rng)],
                      "linkId": "c7_2a" if company == "2" else "c7_3a", "text": ""})
        items.append({"answer": [{"valueInteger": likert(rng, 2.0 + 2.4 * s)}],
                      "linkId": "c7_2-3b", "text": ""})
        items.append({"answer": [{"valueInteger": likert(rng, 5.4 - 2.3 * s)}],
                      "linkId": "c7_2-3c", "text": ""})

    if not evening:
        stressed = rng.random() < clamp(0.16 + pheno["stress_event_gain"] * s
                                        + (0.35 if crisis else 0.0), 0.02, 0.95)
        items.append({"answer": [{"valueString": "Yes" if stressed else "No"}],
                      "linkId": "c8_0", "text": ""})
        if stressed:
            items.append({"answer": [{"valueInteger": likert(rng, 3.6 - 1.5 * s)}],
                          "linkId": "c8_1", "text": ""})
            for n, centre in ((2, 4.6 - 1.4 * s), (3, 4.4 - 1.6 * s),
                              (4, 3.0 + 1.8 * s), (5, 3.0 + 1.7 * s)):
                items.append({"answer": [{"valueInteger": likert(rng, centre)}],
                              "linkId": f"c8_{n}", "text": ""})

    items.append({"answer": [{"valueString": str(draw_ao1(rng, s))}],
                  "linkId": "ao_1", "text": ""})

    if not evening and AO6_FIRST_DAY <= day <= AO6_LAST_DAY:
        worried = rng.random() < clamp(0.12 + 0.55 * s + (0.25 if crisis else 0.0),
                                       0.02, 0.95)
        items.append({"answer": [{"valueString": "Yes" if worried else "No"}],
                      "linkId": "ao_6", "text": ""})
        if worried:
            items.append({"answer": [{"valueInteger": likert(rng, 4.6 - 2.2 * s)}],
                          "linkId": "ao_6_1", "text": ""})
            items.append({"answer": [{"valueInteger": likert(rng, 2.4 + 3.2 * s)}],
                          "linkId": "ao_6_2", "text": ""})

    if evening:
        for n, centre in ((0, 4.8 - 1.2 * s), (1, 4.6 - 1.6 * s),
                          (2, 3.2 + 1.7 * s), (3, 4.4 - 1.3 * s)):
            items.append({"answer": [{"valueInteger": likert(rng, centre)}],
                          "linkId": f"ao_3_{n}", "text": ""})
        items.append({"answer": [{"valueInteger": likert(rng, 5.0 - 2.2 * s)}],
                      "linkId": "ao_7", "text": ""})
    return items


ESM_SLOTS = [("esm_morning", 8, 30), ("esm_core1", 11, 45), ("esm_core2", 14, 30),
             ("esm_core3", 17, 15), ("esm_evening", 20, 45)]


# --------------------------------------------------------------------------
# game measurement construction
# --------------------------------------------------------------------------


def draw_measurement(kind, s, rng):
    """Return a numeric value for one measurement, shaped by severity.

    Behavioural markers move with severity in the direction the CBT model
    predicts: approach is slower, decisions take longer, restructuring is less
    accurate, and threat responses tilt towards avoidance.
    """
    if kind == "approach":
        return round(max(1.0, rng.gauss(14.0 + 26.0 * s, 6.0)), 2)
    if kind == "talk":
        return round(max(2.0, rng.gauss(38.0 - 6.0 * s, 11.0)), 2)
    if kind == "dwell":
        return round(max(2.0, rng.gauss(46.0 + 18.0 * s, 15.0)), 2)
    if kind == "lookat":
        return round(max(0.4, rng.gauss(7.6 - 3.4 * s, 2.1)), 2)
    if kind == "minigame":
        return round(max(8.0, rng.gauss(96.0 + 52.0 * s, 26.0)), 2)
    if kind == "breathing":
        return round(max(20.0, rng.gauss(78.0 + 10.0 * s, 12.0)), 2)
    if kind == "task":
        return round(max(4.0, rng.gauss(52.0 + 22.0 * s, 16.0)), 2)
    if kind == "decision":
        return round(max(0.8, rng.gauss(5.4 + 6.2 * s, 2.0)), 2)
    if kind == "social_decision":
        return round(max(1.0, rng.gauss(7.0 + 11.0 * s, 2.8)), 2)
    if kind == "count_small":
        return float(max(1, int(round(rng.gauss(3.0 + 1.6 * s, 1.2)))))
    if kind == "attempts":
        return float(max(1, int(round(rng.gauss(1.9 + 3.1 * s, 1.1)))))
    if kind == "win":
        return 1.0 if rng.random() < clamp(0.94 - 0.42 * s, 0.2, 0.99) else 0.0
    if kind == "correct":
        return 1.0 if rng.random() < clamp(0.88 - 0.40 * s, 0.15, 0.99) else 0.0
    if kind == "restructure":
        # Cognitive restructuring accuracy, the core therapeutic target.
        return 1.0 if rng.random() < clamp(0.85 - 0.46 * s, 0.12, 0.99) else 0.0
    if kind == "belief":
        return 1.0 if rng.random() < clamp(0.80 - 0.44 * s, 0.10, 0.99) else 0.0
    if kind == "threat":
        return 1.0 if rng.random() < clamp(0.78 - 0.48 * s, 0.08, 0.99) else 0.0
    if kind == "fightflight":
        # 0 fight, 1 flight, 2 hide. Avoidance rises with severity.
        weights = [0.42 - 0.30 * s, 0.33, 0.25 + 0.30 * s]
        return float(rng.choices([0, 1, 2], weights=[max(w, 0.02) for w in weights])[0])
    if kind == "index":
        return float(rng.randint(0, 3))
    if kind == "index6":
        return float(rng.randint(0, 5))
    if kind == "points4":
        return float(max(0, int(round(rng.gauss(3.4 - 2.0 * s, 0.8)))))
    if kind == "points2":
        return float(max(0, min(2, int(round(rng.gauss(1.7 - 0.9 * s, 0.5))))))
    if kind == "points14":
        return float(max(0, int(round(rng.gauss(12.0 - 5.0 * s, 1.8)))))
    if kind == "stamp":
        return None  # filled by the caller from the play clock
    raise ValueError(kind)


def game_composition(participant, moment, name, value, unit, attempt, seq, rng, measurement_id):
    envelope = {
        "UserID": participant.uid,
        "SessionID": participant.session,
        "Attempt": attempt,
        "MeasurementID": measurement_id,
        "MeasurementName": name,
        "MeasurementValue": value,
        "MeasurementUnit": unit,
        "Timestamp": stamp_device(moment),
        "TimeTaken": 0,
        "FilePath": None,
        "SAMF_Status": "unprocessed",
        "CheckpointID": 0,
    }
    payload = json.dumps(envelope, separators=(",", ":"))
    rid = f"game-{stamp_id(moment)}-{moment.microsecond // 1000:03d}-{seq}"
    return {
        "fullUrl": f"http://142.93.161.180:8080/fhir/Composition/{rid}",
        "resource": {
            "author": [{"display": name, "reference": f"Patient/{participant.uid}"}],
            "date": stamp_local(moment),
            "id": rid,
            "meta": {"lastUpdated": stamp_tz(moment), "source": source_token(rng),
                     "versionId": "1"},
            "resourceType": "Composition",
            "section": [{
                "code": {"coding": [{"code": "UM-GAME", "display": payload,
                                     "system": "UM-GAME"}]},
                "entry": [{"reference": "Questionnaire/game"}],
                "orderedBy": {"coding": [{"code": "event-date",
                                          "display": "Sorted by Event Date",
                                          "system": "http://terminology.hl7.org/CodeSystem/list-order"}]},
                "text": narrative(payload),
                "title": "Game Results",
            }],
            "status": "final",
            "subject": [{"reference": f"Patient/{participant.uid}"}],
            "text": narrative("Game Results\nResults from Game App"),
            "title": "Game Results",
            "type": {"coding": [{"code": "11488-4", "display": "Consult note",
                                 "system": "http://loinc.org"}]},
        },
        "search": {"mode": "match"},
    }


# --------------------------------------------------------------------------
# MRAST construction
# --------------------------------------------------------------------------

AU_INTENSITY = ["AU01_r", "AU02_r", "AU04_r", "AU05_r", "AU06_r", "AU07_r", "AU09_r",
                "AU10_r", "AU12_r", "AU14_r", "AU15_r", "AU17_r", "AU20_r", "AU23_r",
                "AU25_r", "AU26_r", "AU45_r"]
AU_PRESENCE = ["AU01_c", "AU02_c", "AU04_c", "AU05_c", "AU06_c", "AU07_c", "AU09_c",
               "AU10_c", "AU12_c", "AU14_c", "AU15_c", "AU17_c", "AU20_c", "AU23_c",
               "AU25_c", "AU26_c", "AU28_c", "AU45_c"]


def build_visual(participant, rng, s):
    smiling = clamp(rng.gauss(42.0 - 26.0 * s, 7.0), 0.4, 92.0)
    happy = clamp(rng.gauss(70.0 - 34.0 * s, 12.0), 1.0, 96.0)
    sad = clamp(rng.gauss(5.0 + 14.0 * s, 3.5), 0.0, 60.0)
    return {"Visual": {
        "C1_emotion_AngryFrames_percentage": round(clamp(rng.gauss(0.6 + 3.0 * s, 0.6), 0, 40), 3),
        "C1_emotion_DisgustFrames_percentage": round(clamp(rng.gauss(9.0 + 5.0 * s, 3.0), 0, 60), 3),
        "C1_emotion_FearFrames_percentage": round(clamp(rng.gauss(2.0 + 7.0 * s, 1.4), 0, 50), 3),
        "C1_emotion_HappyFrames_percentage": round(happy, 3),
        "C1_emotion_SadnessFrames_percentage": round(sad, 3),
        "C1_emotion_SurpriseFrames_percentage": round(clamp(rng.gauss(3.4, 1.2), 0, 30), 3),
        "C2_emotion_AngryFrames_intensity": round(clamp(rng.gauss(0.3 + 0.5 * s, 0.15), 0, 5), 3),
        "C2_emotion_DisgustFrames_intensity": round(clamp(rng.gauss(0.85, 0.2), 0, 5), 3),
        "C2_emotion_FearFrames_intensity": round(clamp(rng.gauss(0.9 + 0.6 * s, 0.2), 0, 5), 3),
        "C2_emotion_HappyFrames_intensity": round(clamp(rng.gauss(1.7 - 0.7 * s, 0.25), 0, 5), 3),
        "C2_emotion_SadnessFrames_intensity": round(clamp(rng.gauss(1.2 + 0.7 * s, 0.25), 0, 5), 3),
        "C2_emotion_SurpriseFrames_intensity": round(clamp(rng.gauss(1.5, 0.3), 0, 5), 3),
        "C3_NeutralFrames_percentage": round(clamp(rng.gauss(2.0 + 4.0 * s, 1.0), 0, 60), 3),
        "C3_total_emotion_variability": round(clamp(rng.gauss(5.2 - 1.6 * s, 0.9), 0.5, 12), 3),
        "C4_eyebrow_movement_intensity": round(clamp(rng.gauss(0.62, 0.14), 0, 5), 3),
        "C4_eyebrow_movement_percentage": round(clamp(rng.gauss(31.0, 6.0), 0, 100), 3),
        "C5_looking_down_Frames_Percentage": round(clamp(rng.gauss(44.0 + 22.0 * s, 9.0), 0, 100), 3),
        "C6_frowns_intensity": round(clamp(rng.gauss(1.1 + 0.8 * s, 0.25), 0, 5), 3),
        "C6_frowns_percentage": round(clamp(rng.gauss(24.0 + 22.0 * s, 6.0), 0, 100), 3),
        "C7_head_moving_frames_percentage": round(clamp(rng.gauss(56.0 - 12.0 * s, 9.0), 0, 100), 3),
        "C7_face_moving_frames_percentage": round(clamp(rng.gauss(78.0 - 10.0 * s, 8.0), 0, 100), 3),
        "C7_head_facing_away_updown_frames_percentage": round(clamp(rng.gauss(1.1 + 1.2 * s, 0.5), 0, 100), 3),
        "C7_head_facing_away_leftright_frames_percentage": round(clamp(rng.gauss(13.0 + 9.0 * s, 4.0), 0, 100), 3),
        "C7_head_facing_away_zdirection_frames_percentage": round(clamp(rng.gauss(0.2, 0.2), 0, 100), 3),
        "C7_head_down_frames_percentage": round(clamp(rng.gauss(80.0 + 12.0 * s, 8.0), 0, 100), 3),
        "C8_rotational_energy_frames_low_percentage": round(clamp(rng.gauss(33.0 + 10.0 * s, 6.0), 0, 100), 3),
        "C8_rotational_energy_frames_moderate_percentage": round(clamp(rng.gauss(15.0 - 4.0 * s, 4.0), 0, 100), 3),
        "C8_rotational_energy_frames_high_percentage": round(clamp(rng.gauss(1.8 - 0.8 * s, 0.6), 0, 100), 3),
        "C9_mouth_moving_frames_percentage": round(clamp(rng.gauss(95.0 - 8.0 * s, 4.0), 0, 100), 3),
        "C9_mouth_moving_frames_intensity": round(clamp(rng.gauss(0.56, 0.12), 0, 5), 3),
        "C10_lips_press_frames_percentage": round(clamp(rng.gauss(6.0 + 6.0 * s, 2.0), 0, 100), 3),
        "C10_lips_press_frames_intensity": round(clamp(rng.gauss(0.93, 0.2), 0, 5), 3),
        "C11_down_angled_mouth_corners_frames_intensity": round(clamp(rng.gauss(0.2 + 0.5 * s, 0.1), 0, 5), 3),
        "C11_down_angled_mouth_corners_frames_percentage": round(clamp(rng.gauss(0.2 + 4.0 * s, 0.5), 0, 100), 3),
        "C12_smiling_frames_intensity": round(clamp(rng.gauss(1.65 - 0.75 * s, 0.25), 0, 5), 3),
        "C12_smiling_frames_percentage": round(smiling, 3),
        "C13_anxiety_frames_intensity": round(clamp(rng.gauss(0.15 + 1.3 * s, 0.3), 0, 5), 3),
        "C13_anxiety_frames_percentage": round(clamp(rng.gauss(1.0 + 22.0 * s, 4.0), 0, 100), 3),
    }}


def build_speech(participant, rng, s):
    return {"Speech": {
        "B1_speech_rate": round(clamp(rng.gauss(2.6 - 0.7 * s, 0.28), 0.6, 5.0), 3),
        "B2_engagement_f1_mean": round(rng.gauss(521.0, 42.0), 3),
        "B2_engagement_f2_mean": round(rng.gauss(1581.0, 90.0), 3),
        "B2_engagement_f3_mean": round(rng.gauss(2560.0, 110.0), 3),
        "B2_engagement_f4_mean": round(rng.gauss(3514.0, 120.0), 3),
        "B2_engagement_amplitude_diff_H1_A3": round(rng.gauss(2366.0, 210.0), 3),
        "B2_engagement_pitch_avg": round(clamp(rng.gauss(197.0 - 18.0 * s, 21.0), 80, 320), 3),
        "B2_engagement_intensity_mean": round(clamp(rng.gauss(59.0 - 4.4 * s, 3.1), 35, 80), 3),
        "B2_engagement_f2_range_max": round(rng.gauss(3017.0, 190.0), 3),
        "B2_engagement_f2_range_min": round(rng.gauss(392.0, 45.0), 3),
        "B2_engagement_f2_range": round(clamp(rng.gauss(2600.0 - 520.0 * s, 260.0), 200, 4000), 3),
        "B2_engagement_f0_mean": round(clamp(rng.gauss(194.0 - 16.0 * s, 20.0), 80, 320), 3),
        "B2_engagement_localJitter": round(clamp(rng.gauss(0.017 + 0.006 * s, 0.003), 0.001, 0.09), 4),
        "B3_voiced_syllables": round(clamp(rng.gauss(72.0 - 16.0 * s, 9.0), 8, 200), 3),
        "B3_number_of_pauses": round(clamp(rng.gauss(6.2 + 6.4 * s, 1.7), 0, 40), 3),
        "B3_speaking_balance": round(clamp(rng.gauss(0.52 - 0.13 * s, 0.06), 0.05, 0.95), 3),
        "B4_articulation_rate": round(clamp(rng.gauss(4.65 - 0.75 * s, 0.32), 1.5, 8.0), 3),
        "B5_voice_quality_localabsoluteJitter": round(clamp(rng.gauss(8.7e-05, 1.4e-05), 1e-05, 5e-04), 6),
        "B5_voice_quality_localShimmer": round(clamp(rng.gauss(0.076 + 0.018 * s, 0.012), 0.01, 0.3), 4),
        "B5_voice_quality_localdbShimmer": round(clamp(rng.gauss(0.83 + 0.17 * s, 0.11), 0.1, 3.0), 3),
        "B5_voice_quality_mean_harmonics_to_noise": round(clamp(rng.gauss(13.4 - 2.1 * s, 1.4), 3, 25), 3),
        "B6_monotonous_speech_syllable_duration": round(clamp(rng.gauss(0.216 + 0.05 * s, 0.02), 0.08, 0.6), 3),
        "B6_monotonous_speech_speaking_duration": round(clamp(rng.gauss(14.8 - 2.6 * s, 2.4), 2, 60), 3),
        "B6_monotonous_speech_pausing_duration": round(clamp(rng.gauss(3.4 + 3.6 * s, 1.1), 0.2, 30), 3),
        "B6_monotonous_speech_speaking_duration_percentage": round(clamp(rng.gauss(78.0 - 13.0 * s, 6.0), 20, 99), 3),
    }}


def build_linguistic(participant, video_id, rng, total_videos, s):
    neg = clamp(rng.gauss(14.0 + 17.0 * s, 4.0), 0.5, 80.0)
    pos = clamp(rng.gauss(30.0 - 16.0 * s, 6.0), 0.5, 80.0)
    neutral = clamp(100.0 - neg - pos, 1.0, 98.0)
    return {
        "video_id": video_id,
        "A1_Use_of_firstperson_pronouns_percentage": round(clamp(rng.gauss(7.6 + 4.4 * s, 1.5), 0.5, 30), 3),
        "A1_Use_of_firstperson_pronouns_words_normalized": round(clamp(rng.gauss(0.076 + 0.044 * s, 0.015), 0.005, 0.3), 4),
        "A2_Use_of_negatively_valanced_words": round(neg, 3),
        "A2_sentiment_sentece": round(clamp(rng.gauss(0.32 - 0.44 * s, 0.16), -1.0, 1.0), 3),
        "A2_Use_of_negatively_valanced_words_positive_percentage": round(pos, 3),
        "A2_Use_of_negatively_valanced_words_positive_words_normalized": round(pos / 100.0, 4),
        "A2_Use_of_negatively_valanced_words_negative_percentage": round(neg, 3),
        "A2_Use_of_negatively_valanced_words_negative_words_normalized": round(neg / 100.0, 4),
        "A2_Use_of_negatively_valanced_words_neutral_percentage": round(neutral, 3),
        "A2_Use_of_negatively_valanced_words_neutral_words_normalized": round(neutral / 100.0, 4),
        "A2_Sentiment_sentece_positive_percentage": round(pos, 3),
        "A2_Sentiment_sentece_negative_percentage": round(neg, 3),
        "A2_Sentiment_sentece_neutral_percentage": round(neutral, 3),
        "A3_Explicit_mention_of_depression_words_percentage": round(clamp(rng.gauss(0.4 + 2.4 * s, 0.4), 0, 20), 3),
        "A3_Explicit_mention_of_depression_words_normalized": round(clamp(rng.gauss(0.004 + 0.024 * s, 0.004), 0, 0.2), 4),
        "A4_Use_of_absolutist_words_small_percentage": round(clamp(rng.gauss(1.5 + 2.9 * s, 0.6), 0, 20), 3),
        "A4_Use_of_absolutist_words_small_normalized": round(clamp(rng.gauss(0.015 + 0.029 * s, 0.006), 0, 0.2), 4),
        "A4_Use_of_absolutist_words_full_percentage": round(clamp(rng.gauss(2.4 + 3.8 * s, 0.8), 0, 25), 3),
        "A4_Use_of_absolutist_words_full_normalized": round(clamp(rng.gauss(0.024 + 0.038 * s, 0.008), 0, 0.25), 4),
        "A5_Focusing_on_past_words_percentage": round(clamp(rng.gauss(3.6 + 2.6 * s, 0.9), 0, 25), 3),
        "A5_Focusing_on_past_words_normalized": round(clamp(rng.gauss(0.036 + 0.026 * s, 0.009), 0, 0.25), 4),
        "A61_1_Syntactic_complexity_sentece_length": round(clamp(rng.gauss(13.4 - 3.0 * s, 2.0), 3, 40), 3),
        "A61_2_Syntactic_complexity_sentece_complexity": round(clamp(rng.gauss(2.9 - 0.7 * s, 0.4), 0.5, 8), 3),
        "A62_1_Lexical_complexity_lexical_diversity": round(clamp(rng.gauss(0.62 - 0.11 * s, 0.05), 0.1, 0.99), 3),
        "A62_2_Lexical_complexity_lexical_sophistication": round(clamp(rng.gauss(0.34 - 0.07 * s, 0.04), 0.05, 0.95), 3),
        "A62_3_Lexical_complexity_lexical_density": round(clamp(rng.gauss(0.51 - 0.05 * s, 0.04), 0.1, 0.95), 3),
        "total_videos": total_videos,
        "depressive": 1 if s > 0.62 else 0,
    }


def build_aus(participant, rng, duration_s, fps, s):
    """Per frame action unit series, in the shape OpenFace produces."""
    frames = []
    n = int(duration_s * fps)
    # Slow drifting baselines make the series look like a real face rather
    # than independent noise per frame.
    phase = {au: rng.uniform(0, math.tau) for au in AU_INTENSITY}
    period = {au: rng.uniform(3.0, 14.0) for au in AU_INTENSITY}
    level = {}
    for au in AU_INTENSITY:
        if au == "AU12_r":
            level[au] = clamp(1.15 - 0.75 * s, 0.05, 3.0)
        elif au == "AU06_r":
            level[au] = clamp(0.75 - 0.45 * s, 0.02, 3.0)
        elif au == "AU04_r":
            level[au] = clamp(0.35 + 1.15 * s, 0.02, 3.5)
        elif au == "AU15_r":
            level[au] = clamp(0.18 + 0.75 * s, 0.02, 3.0)
        elif au == "AU07_r":
            level[au] = clamp(0.20 + 0.60 * s, 0.02, 3.0)
        elif au == "AU45_r":
            level[au] = clamp(0.20 + 0.35 * s, 0.02, 2.0)
        else:
            level[au] = clamp(rng.gauss(0.30, 0.16), 0.0, 2.0)
    for i in range(n):
        t = i / fps
        frame = {"frame": i + 1, "timestamp": round(t, 3)}
        for au in AU_INTENSITY:
            wave = math.sin(math.tau * t / period[au] + phase[au])
            value = level[au] * (1.0 + 0.55 * wave) + rng.gauss(0, 0.09)
            frame[au] = round(clamp(value, 0.0, 5.0), 2)
        for auc in AU_PRESENCE:
            base = auc.replace("_c", "_r")
            if base in frame:
                frame[auc] = 1.0 if frame[base] > 0.62 else 0.0
            else:
                frame[auc] = 1.0 if rng.random() < 0.12 else 0.0
        frames.append(frame)
    return {"aus": frames}


def mrast_composition(participant, moment, pipeline, rid_prefix, payload, video_id, rng):
    display = repr(payload) if payload is not None else "None"
    rid = f"{rid_prefix}-{stamp_id(moment)}"
    return {
        "fullUrl": f"http://142.93.161.180:8080/fhir/Composition/{rid}",
        "resource": {
            "author": [{"display": video_id, "reference": f"Patient/{participant.uid}"}],
            "date": stamp_z(moment),
            "id": rid,
            "meta": {"lastUpdated": stamp_tz(moment), "source": source_token(rng),
                     "versionId": "1"},
            "resourceType": "Composition",
            "section": [{
                "code": {"coding": [{"code": pipeline, "display": display,
                                     "system": pipeline}]},
                "entry": [{"reference": f"DocumentReference/{video_id}"}],
                "orderedBy": {"coding": [{"code": "event-date",
                                          "display": "Sorted by Event Date",
                                          "system": "http://terminology.hl7.org/CodeSystem/list-order"}]},
                "text": narrative("MRAST Results"),
                "title": "MRAST Results",
            }],
            "status": "final",
            "subject": [{"reference": f"Patient/{participant.uid}"}],
            "text": narrative("MRAST Results\nResults from MRAST pipeline"),
            "title": "MRAST Results",
            "type": {"coding": [{"code": "11488-4", "display": "Consult note",
                                 "system": "http://loinc.org"}]},
        },
        "search": {"mode": "match"},
    }


# --------------------------------------------------------------------------
# main generation
# --------------------------------------------------------------------------


def generate(profile_name, fps, out_path):
    profile = PROFILES[profile_name]
    master = random.Random(profile["seed"])
    start = profile["start_date"]
    org_ref = f"Organization/{profile['org_name']}"

    patients = []
    engagement_inputs = []
    measurement_counter = 10000

    for entry in profile["roster"]:
        rng = random.Random(master.randint(0, 2 ** 31))
        p = Participant(profile, entry, rng, start)
        pheno = profile["phenotype"]

        game_records = []
        questionnaires = []
        documents = []
        analyses = []
        # Every task the Companion App scheduled for this participant, with the
        # outcome. The engagement exports are built from this list.
        tasks = []

        def task(kind, category, day, moment=None):
            tasks.append({"kind": kind, "category": category, "day": day,
                          "module": module_of_day(day), "completed": moment is not None,
                          "moment": moment})

        # ---- clinical instruments on their scheduled windows ----
        def schedule(windows, kind):
            task_kind = CLINICAL_TASK_KINDS[kind][1 if p.adolescent else 0]
            for occasion, win in enumerate(windows):
                day = win[rng.randint(0, len(win) - 1)]
                if not p.app_active(day):
                    task(task_kind, "Questionnaire", day)
                    continue
                keep = clamp(p.engagement + 0.18, 0.2, 0.98)
                if p.incident_day is not None:
                    keep = 0.97          # closely followed after the event
                if rng.random() > keep:
                    task(task_kind, "Questionnaire", day)
                    continue
                moment = dt.datetime.combine(start + dt.timedelta(days=day),
                                             dt.time(rng.randint(9, 20), rng.randint(0, 59),
                                                     rng.randint(0, 59)))
                qid, items = build_clinical(p, day, moment, kind, occasion, len(windows), rng)
                questionnaires.append(make_qr(p, qid, moment, items, rng, occasion))
                task(task_kind, "Questionnaire", day, moment)

        schedule(ANXIETY_WINDOWS, "anxiety")
        schedule(DEPRESSION_WINDOWS, "depression")
        schedule(WELLBEING_WINDOWS, "wellbeing")
        schedule(RESILIENCE_WINDOWS, "resilience")

        # privacy, baseline only
        day = PRIVACY_WINDOWS[0][rng.randint(0, len(PRIVACY_WINDOWS[0]) - 1)]
        moment = dt.datetime.combine(start + dt.timedelta(days=day),
                                     dt.time(rng.randint(9, 20), rng.randint(0, 59)))
        qid, items = build_privacy(p, rng)
        questionnaires.append(make_qr(p, qid, moment, items, rng, 0))
        task("privacy", "Questionnaire", day, moment)

        # acceptance instruments, only for participants still present at the end
        for variant in ("utaut2_game", "utaut2_comp", "ueq_s_game", "ueq_s_comp"):
            day = ACCEPTANCE_WINDOWS[0][rng.randint(0, len(ACCEPTANCE_WINDOWS[0]) - 1)]
            present = p.app_active(ACCEPTANCE_WINDOWS[0][0])
            moment = None
            if present:
                moment = dt.datetime.combine(start + dt.timedelta(days=day),
                                             dt.time(rng.randint(9, 20), rng.randint(0, 59)))
                qid, items = build_acceptance(p, variant, rng)
                questionnaires.append(make_qr(p, qid, moment, items, rng, 0))
            if variant in ACCEPTANCE_TASK_KINDS:
                task(ACCEPTANCE_TASK_KINDS[variant], "Questionnaire", day, moment)

        # ---- ESM, five prompts a day for the whole study ----
        for day in range(0, LAST_DAY + 1):
            for slot, hour, minute in ESM_SLOTS:
                if not p.app_active(day) or rng.random() > p.compliance(day):
                    task(slot, "Esm", day)
                    continue
                moment = dt.datetime.combine(
                    start + dt.timedelta(days=day),
                    dt.time(hour, minute)) + dt.timedelta(minutes=rng.randint(-25, 25))
                items = build_esm(p, slot, day, rng, pheno)
                questionnaires.append(make_qr(p, slot, moment, items, rng, day))
                task(slot, "Esm", day, moment)

        # ---- diary videos, their questionnaires and the MRAST analyses ----
        for slot, win in DIARY_WINDOWS:
            # The app schedules week 4 as two diary sets; this calendar has one,
            # filed under the first of the app's two task kinds.
            task_kind = "diary_week4_1" if slot == "week4" else f"diary_{slot}"
            day = win[rng.randint(0, len(win) - 1)]
            if not p.app_active(day) or rng.random() > clamp(p.engagement, 0.2, 0.95):
                task(task_kind, "Diary", day)
                continue
            moment = dt.datetime.combine(start + dt.timedelta(days=day),
                                         dt.time(rng.randint(16, 21), rng.randint(0, 59),
                                                 rng.randint(0, 59)))
            qid, items = build_diary_questionnaire(p, slot, rng)
            questionnaires.append(make_qr(p, qid, moment, items, rng, 0))
            task(task_kind, "Diary", day, moment)

            video_id = f"diary-video-{stamp_id(moment)}"
            documents.append({
                "content": [{"attachment": {"contentType": "video/mp4",
                                            "title": "Patient's Diary Video",
                                            "url": hashlib.md5(video_id.encode()).hexdigest()}}],
                "date": stamp_z(moment),
                "id": video_id,
                "meta": {"lastUpdated": stamp_tz(moment), "source": source_token(rng),
                         "versionId": "1"},
                "resourceType": "DocumentReference",
                "status": "current",
                "subject": {"reference": f"Patient/{p.uid}"},
                "type": {"coding": [{"code": "34108-1", "display": "Diary video",
                                     "system": "http://loinc.org"}],
                         "text": "Diary video"},
            })

            level = p.symptom_level(day)
            analysed = moment + dt.timedelta(hours=rng.randint(2, 40))
            duration = rng.uniform(28.0, 62.0)
            analyses.append(mrast_composition(p, analysed, "UM-VISUAL", "visual-features",
                                              build_visual(p, rng, level), video_id, rng))
            analyses.append(mrast_composition(p, analysed, "UM-SPEECH", "speech-features",
                                              build_speech(p, rng, level), video_id, rng))
            analyses.append(mrast_composition(p, analysed, "UM-FEATURES", "linguistic-features",
                                              build_linguistic(p, video_id, rng, len(DIARY_WINDOWS), level),
                                              video_id, rng))
            analyses.append(mrast_composition(p, analysed, "UM-AUS", "aus",
                                              build_aus(p, rng, duration, fps, level), video_id, rng))
            analyses.append(mrast_composition(p, analysed, "UM-SYMPTOMS", "symptoms",
                                              None, video_id, rng))
            analyses.append(mrast_composition(p, analysed, "UM-LLM", "llm",
                                              None, video_id, rng))

        # ---- game play, in bursts inside each module window ----
        seq = 0
        balance = STARTING_CREDITS
        first_play = {}

        def credit_change(caller, delta, moment):
            nonlocal seq, measurement_counter, balance
            balance = max(0.0, balance + delta)
            for name, value in ((f"CreditsAdjustment-{caller}", delta),
                                ("CreditsAdjustment-RemainingValue", balance)):
                seq += 1
                measurement_counter += 1
                game_records.append(game_composition(
                    p, moment, name, float(value), "number", 1, seq, rng, measurement_counter))
                moment += dt.timedelta(seconds=1)

        for module in range(1, 6):
            if p.dropout_module and module > p.dropout_module:
                break
            plan = list(GAME_PLAN[module])
            partial = p.dropout_module == module
            if partial:
                # The participant abandons part way through the module.
                plan = plan[:max(2, int(len(plan) * rng.uniform(0.15, 0.55)))]

            sessions = p.module_sessions.get(module, [])
            if not sessions:
                continue
            chunks = max(1, len(sessions))
            per_chunk = math.ceil(len(plan) / chunks)
            attempts = {}

            for chunk_index, day in enumerate(sessions):
                chunk = plan[chunk_index * per_chunk:(chunk_index + 1) * per_chunk]
                if not chunk:
                    continue
                clock_time = dt.datetime.combine(
                    start + dt.timedelta(days=day),
                    dt.time(rng.randint(14, 20), rng.randint(0, 59), rng.randint(0, 59)))
                first_play.setdefault(module, clock_time)
                for checkpoint, name, unit, kind in chunk:
                    if kind.startswith("credit:"):
                        clock_time += dt.timedelta(seconds=rng.randint(6, 90))
                        credit_change(name[len("CreditsAdjustment-"):],
                                      float(kind[len("credit:"):]), clock_time)
                        clock_time += dt.timedelta(seconds=2)
                        continue
                    seq += 1
                    measurement_counter += 1
                    burst = rng.uniform(6.0, 90.0)
                    p.play_clock += burst
                    clock_time += dt.timedelta(seconds=int(burst))
                    if kind == "stamp":
                        value = round(p.play_clock, 2)
                    else:
                        value = draw_measurement(kind, p.symptom_level(day), rng)
                    attempts[name] = attempts.get(name, 0) + 1
                    game_records.append(game_composition(
                        p, clock_time, name, value, unit, attempts[name], seq, rng,
                        measurement_counter))

                # the module's shop purchases, once, when its story is reached
                if chunk_index == 0:
                    for item, price in PURCHASES.get(module, []):
                        clock_time += dt.timedelta(seconds=rng.randint(20, 200))
                        credit_change(f"ItemBought-{item}", -price, clock_time)
                        clock_time += dt.timedelta(seconds=2)

                # rewards that accompany play
                for caller in CREDIT_EVENTS.get(module, []):
                    if rng.random() > 0.55:
                        continue
                    clock_time += dt.timedelta(seconds=rng.randint(20, 200))
                    credit_change(caller, float(rng.choice([10, 10, 15, 20, 25, 30])), clock_time)
                    clock_time += dt.timedelta(seconds=2)

        questionnaires.sort(key=lambda q: q["meta"]["lastUpdated"])
        game_records.sort(key=lambda g: g["resource"]["date"])
        documents.sort(key=lambda d: d["date"])
        analyses.sort(key=lambda a: a["resource"]["date"])

        last_updated = stamp_tz(dt.datetime.combine(start, dt.time(9, 0)))
        fhir_patient = {
            "birthDate": p.birth_date.isoformat(),
            "communication": [{"language": {"coding": [
                {"code": p.language, "system": "urn:ietf:bcp:47"}]}}],
            "gender": p.gender,
            "generalPractitioner": [{
                "display": profile["investigator"].split(" (")[0],
                "reference": profile["investigator"].split("(")[1].rstrip(")")}],
            "id": p.uid,
            "managingOrganization": {"display": profile["org_name"], "reference": org_ref},
            "meta": {"lastUpdated": last_updated, "source": source_token(rng),
                     "versionId": "1"},
            "name": [{"family": p.name.split()[-1], "given": p.name.split()[:-1]}],
            "resourceType": "Patient",
        }

        summary = {
            "document_references_count": len(documents),
            "game_compositions_count": len(game_records),
            "other_compositions_count": len(analyses),
            "questionnaire_responses_count": len(questionnaires),
            "total_compositions_count": len(game_records) + len(analyses),
            "total_resources": len(documents) + len(game_records) + len(analyses)
                               + len(questionnaires),
        }

        engagement_inputs.append((p, tasks, first_play))
        patients.append({
            "detailed_resources": {
                "document_references": documents,
                "game_compositions": game_records,
                "other_compositions": analyses,
                "questionnaire_responses": questionnaires,
            },
            "organization_info": {"display": profile["org_name"],
                                  "id": profile["org_numeric_id"], "reference": org_ref},
            "patient_basic_info": {
                "birth_date": p.birth_date.isoformat(),
                "communication_language": p.language,
                "gender": p.gender,
                "general_practitioner": profile["investigator"],
                "last_updated": last_updated,
                "patient_id": p.uid,
                "patient_name": p.name,
            },
            "raw_fhir_resources": {"detailed_patient_info": fhir_patient,
                                   "patient_resource": fhir_patient},
            "resource_summary": summary,
        })

    totals = {
        "document_references": sum(x["resource_summary"]["document_references_count"] for x in patients),
        "game_compositions": sum(x["resource_summary"]["game_compositions_count"] for x in patients),
        "other_compositions": sum(x["resource_summary"]["other_compositions_count"] for x in patients),
        "questionnaire_responses": sum(x["resource_summary"]["questionnaire_responses_count"] for x in patients),
        "total_compositions": sum(x["resource_summary"]["total_compositions_count"] for x in patients),
        "total_resources": sum(x["resource_summary"]["total_resources"] for x in patients),
    }
    export = {
        "date_range": {"from": start.isoformat(),
                       "to": (start + dt.timedelta(days=LAST_DAY)).isoformat()},
        "organization_id": profile["org_numeric_id"],
        "organization_info": {
            "country": profile["org_country"],
            "name": profile["org_name"],
            "numeric_id": profile["org_numeric_id"],
            "reference": org_ref,
        },
        "organization_summary": {
            "failed_analyses": 0,
            "patient_count": len(patients),
            "resource_totals": totals,
        },
        "patients": patients,
        "request_timestamp": dt.datetime.combine(
            start + dt.timedelta(days=LAST_DAY + 6), dt.time(11, 42, 13, 931800)).isoformat(),
    }

    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(export, handle, ensure_ascii=False)
    return export, patients, engagement_inputs


def outcome_counts(tasks):
    completed = sum(1 for t in tasks if t["completed"])
    return {"completed": completed, "missed_or_initiated": len(tasks) - completed,
            "pending_or_unfinished": 0, "canceled": 0, "total": len(tasks)}


def outcome_breakdown(tasks):
    by_category = {}
    by_kind = {}
    for t in tasks:
        by_category.setdefault(t["category"], []).append(t)
        by_kind.setdefault(t["kind"], []).append(t)
    return {"engagement": outcome_counts(tasks),
            "by_category": {k: outcome_counts(v) for k, v in by_category.items()},
            "by_kind": {k: outcome_counts(v) for k, v in by_kind.items()}}


def task_status_record(p, tasks, start, sequence):
    """One participant of the Companion App task status export."""
    by_module = {}
    for t in tasks:
        by_module.setdefault(str(t["module"]), []).append(t)
    by_sequence = {}
    for number in (1, 2, 3):
        if number == sequence:
            by_sequence[str(number)] = {
                "engagement": outcome_counts(tasks),
                "by_module": {m: outcome_breakdown(v) for m, v in sorted(by_module.items())}}
        else:
            by_sequence[str(number)] = {"engagement": outcome_counts([]), "by_module": {}}
    registered = dt.datetime.combine(start, dt.time(8, 0), tzinfo=dt.timezone.utc)
    record = {"user_id": p.uid,
              "current_module": module_of_day(min(p.app_stop_day, LAST_DAY)),
              "current_sequence": sequence,
              "registered_at": int(registered.timestamp() * 1000)}
    record.update(outcome_breakdown(tasks))
    record["by_sequence"] = by_sequence
    return record


def module_status_record(p, tasks, first_play, start):
    """One participant of the module status export. Windows are schedule states:
    a window is completed once it has elapsed, whether or not anything was done
    in it, and windows after the participant stopped are not started."""
    careplan = str(uuid.UUID(hashlib.md5((p.uid + "careplan").encode()).hexdigest()))
    completed, not_started = [], []
    day_moment = lambda day, hour=0: dt.datetime.combine(start + dt.timedelta(days=day), dt.time(hour, 0))

    for module in range(0, INTERVENTION_WEEKS + CLOSING_WEEKS + 1):
        first, after = module_window_days(module)
        entry = {"created_at": stamp_z(day_moment(first)), "first_completed_task": None,
                 "module_id": f"module{module}", "updated_at": stamp_tz(day_moment(min(after, LAST_DAY + 1)))}
        done = [t for t in tasks if t["module"] == module and t["completed"]]
        if done:
            earliest = min(done, key=lambda t: t["moment"])
            entry["first_completed_task"] = {
                "completed_at": stamp_tz(earliest["moment"]),
                "task_id": f"{careplan}-{tasks.index(earliest) + 1}"}
        if first > p.app_stop_day:
            entry["updated_at"] = entry["created_at"]
            not_started.append(entry)
        else:
            completed.append(entry)

    for module in range(1, INTERVENTION_WEEKS + 1):
        first, after = module_window_days(module)
        entry = {"created_at": stamp_z(day_moment(first)), "first_completed_task": None,
                 "module_id": f"module{module}-game", "updated_at": stamp_tz(day_moment(after))}
        if module in first_play:
            entry["first_completed_task"] = {
                "completed_at": stamp_tz(first_play[module]),
                "task_id": f"{careplan}-g-{MODULE_OPENING_CHECKPOINT[module]}"}
        if p.dropout_module and module > p.dropout_module:
            entry["updated_at"] = entry["created_at"]
            not_started.append(entry)
        else:
            completed.append(entry)

    return {"completed_modules": completed,
            "not_started_modules": not_started,
            "partially_completed_modules": [],
            "patient_created_at": stamp_tz(day_moment(0, 8)),
            "user_id": p.uid}


def write_engagement(profile_name, export, engagement_inputs, out_path, sequence=1):
    """Writes the three engagement exports next to the study export and returns their paths."""
    profile = PROFILES[profile_name]
    start = profile["start_date"]
    requested = dt.datetime.fromisoformat(export["request_timestamp"])
    stamp = requested.strftime("%Y-%m-%dT%H_%M_%S") + f".{requested.microsecond // 1000:03d}Z"
    prefix = os.path.join(os.path.dirname(out_path) or ".", profile["org_name"].replace("-", "_"))

    task_status = {"ok": True, "data": [task_status_record(p, tasks, start, sequence)
                                         for p, tasks, _ in engagement_inputs]}
    module_status = {
        "data": [module_status_record(p, tasks, first_play, start)
                 for p, tasks, first_play in engagement_inputs],
        "date_range": {"from": start.isoformat(), "to": requested.date().isoformat()},
        "organization_id": profile["org_numeric_id"],
        "organization_name": profile["org_name"],
        "total_patients": len(engagement_inputs),
    }
    outputs = [(f"{prefix}-companion-task-status-{stamp}.json", task_status),
               (f"{prefix}-completeness-status-{stamp}.json", module_status),
               (f"{prefix}-engagement-period-{stamp}.json", module_status)]
    for path, payload in outputs:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
    return [path for path, _ in outputs]


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", default="miskatonic", choices=sorted(PROFILES))
    parser.add_argument("--out", required=False)
    parser.add_argument("--fps", type=float, default=30.0,
                        help="frame rate of the generated action unit series")
    parser.add_argument("--list-profiles", action="store_true")
    parser.add_argument("--no-engagement", action="store_true",
                        help="write only the study export, not the engagement exports")
    args = parser.parse_args()

    if args.list_profiles:
        for name, prof in sorted(PROFILES.items()):
            print(f"{name}: {prof['org_name']} ({prof['org_country']}), "
                  f"{len(prof['roster'])} participants, investigator {prof['investigator']}")
        return 0

    out = args.out or f"{PROFILES[args.profile]['org_name']}-Study-Data-synthetic.json"
    export, patients, engagement_inputs = generate(args.profile, args.fps, out)

    completed = sum(1 for p in patients
                    if p["resource_summary"]["game_compositions_count"] > 0)
    print(f"wrote {out}")
    print(f"  participants        {export['organization_summary']['patient_count']}")
    print(f"  with game data      {completed}")
    for key, value in export["organization_summary"]["resource_totals"].items():
        print(f"  {key:<22}{value}")
    if not args.no_engagement:
        for path in write_engagement(args.profile, export, engagement_inputs, out):
            print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
