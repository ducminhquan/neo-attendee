# Tasks: Let a person answer Webex's CAPTCHA

- [x] T001 Look at the real CAPTCHA: how it is recognized, a wrong answer, another picture
- [x] T002 [US1] Payload: recognize the CAPTCHA, enter an answer, ask for another picture
- [x] T003 [US1] Join step: report the picture, wait for a person, time out, leave, with tests
- [x] T004 [US1] `bots/captcha.py` and the controller: keep the picture, pass on the answer, with tests
- [x] T005 [US2] API endpoint, with tests
- [x] T006 [US1] Bot's page, with tests
- [x] T007 `docs/webex.md`, `docs/openapi.yml`, version 1.122.0
- [x] T008 Run the join step against the real page: picture, wrong answer, another picture, nobody answers
- [x] T009 Ponytail review: no must-fix findings
- [ ] T010 A person answers rightly in a real meeting, and the bot joins
