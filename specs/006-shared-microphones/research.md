# Research: telling the voices of a shared microphone apart

Each account was cut into utterances as the bot does (0.7 s of silence or 15 s), sent as MP3 through the models of
neo-sherpa-openai-stt 0.4 (its spec 004) and grouped from the returned vectors.

| Set | What | Accounts |
|---|---|---|
| VIVOS | Vietnamese read speech, mixed into 12-minute accounts with short replies, echo and unequal shares | 12 single, 24 with 2 to 7 voices |
| AMI | real English meetings, up to 25 minutes, with true speakers: one distant microphone for the room, one headset for each single account | 24 single, 16 rooms with 3 or 4 voices |
| 2026-12-24 | a real Vietnamese Teams meeting, no truth but one account per person except the room | 7 single, 1 room |

## R1. How to group

Utterances of the same person are less alike the worse the microphone is: median cosine 0.8 in VIVOS, 0.47 to 0.68 in AMI
rooms, 0.70 in the Teams meeting. Different people: 0.37 to 0.63, 0.20 to 0.34 and 0.24. So the usual rule, average
similarity of all pairs above a fixed value, has no value that fits all:

| Rule | VIVOS rooms missed | VIVOS wrong voice | AMI rooms missed | AMI extra voices | Single accounts split |
|---|---|---|---|---|---|
| average of pairs > 0.55 | 5 of 24 | 17%, 47% | 0 of 16 | 11 | 4 of 36 |
| average of pairs > 0.7 | 0 of 24 | 10%, 21% | 0 of 16 | 47 | 5 of 36 |
| centres > 0.7 | 5 of 24 | 16%, 42% | 0 of 16 | 5 | 2 of 36 |
| centres > 0.75 | 2 of 24 | 13%, 29% | 0 of 16 | 8 | 1 of 36 |
| centres > 0.8 | 1 of 24 | 10%, 25% | 0 of 16 | 9 | 1 of 36 |
| **centres > 0.8, then once more with short speech** | **1 of 24** | **10%, 25%** | **0 of 16** | **6** | **0 of 36** |

(The two VIVOS figures are its train and test speakers.)

**Decision**: join the two groups whose *centres* are most alike while that is above 0.8. A centre averages the noise out,
so the value hardly depends on the microphone. Then give short speech to the nearest voice, and join once more with all of
it. The room missed is a pair of very similar voices.

**Rejected**: a value relative to the account's nearest neighbours: at its best it split 3 of the first 8 single AMI
accounts.

## R2. What counts as a person

20 s of clear speech in two utterances. With 10 s, 4 of 24 single AMI accounts fall apart under "centres > 0.75" instead
of 1: laughter and one-word replies look like a second person. Speech under 1.5 s goes to the nearest voice and never
makes one.

## R3. How soon and how well

- After 3 minutes, all 6 AMI rooms and 21 of 23 VIVOS rooms with two people over 25 s are found; after 6 minutes 14 of 15
  and 23 of 24.
- The number of voices is right within one in 14 of 16 AMI rooms.
- Speech given to the wrong voice: 10% and 25% in VIVOS, where 9% and 16% cannot be avoided because a local voice already
  holds two people or they speak at once; 28% in AMI, unavoidable 23%, since its people talk over each other a lot.
  **So the name on a single line is a help, not evidence.**
- Grouping takes 0.12 s for 1000 vectors (about two hours of a busy room), 0.7 s for 2000.
