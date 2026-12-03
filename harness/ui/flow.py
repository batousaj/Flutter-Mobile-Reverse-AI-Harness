"""The target flow the Pipeline view runs: order, inputs, default tasks."""

# The target flow, in order. Each step's input is the previous step's run;
# agents with an "ask" block get their peers from the same flow.
FLOW = ['01-flutter', '06-screen-inventory', '04-ba-analyst', '02-unit-test', '03-integration-test']


FLOW_INPUT = {'06-screen-inventory': '01-flutter', '04-ba-analyst': '06-screen-inventory',
              '02-unit-test': '04-ba-analyst', '03-integration-test': '04-ba-analyst'}


FLOW_TASKS = {
    '01-flutter': 'List every user-facing feature in this Flutter project, with its entry point (route or widget) '
                  'and main files (path:line). Do not change any file.',
    '06-screen-inventory': 'Double-check the feature list in the input against the source: list every screen and every '
                           'user-facing feature with route, entry points, states and UX notes, and mark what the input '
                           'missed or got wrong. Then build the app for a simulator and take screenshots.',
    '04-ba-analyst': 'Write requirements (Given/When/Then) and a WBS for every feature listed in the input, traced to '
                     'the code. Ask 06 Screen & Feature Inventory about anything missing or unclear.',
    '02-unit-test': 'Using the requirements in the input, run the unit and widget tests, check the business logic '
                    'against the requirements, and summarise every failure with root cause and statistics. '
                    'Do not change any file.',
    '03-integration-test': 'Using the requirements in the input, run the integration tests on a simulator one file at '
                           'a time and check each feature end to end. Ask 06 and 04 to verify expected behaviour. '
                           'Do not change any file.',
}

