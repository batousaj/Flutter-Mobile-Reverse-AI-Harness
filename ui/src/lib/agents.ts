// Display names for agent ids (folder names under agents/).

export const SHORT: Record<string, string> = {
  '01-flutter': 'Flutter',
  '02-unit-test': 'Unit Test',
  '03-integration-test': 'Integration',
  '04-ba-analyst': 'BA',
  '05-output-guard': 'Output Guard',
  '06-screen-inventory': 'Screens',
};

export const ROLE: Record<string, string> = {
  '01-flutter': 'Lists features from the source',
  '06-screen-inventory': 'Double-checks screens and features, simulator build',
  '04-ba-analyst': 'Requirements and WBS from 06’s list',
  '02-unit-test': 'Logic tests against the requirements',
  '03-integration-test': 'Builds and drives the simulator',
};

export const num = (id: string) => id.slice(0, 2);
export const short = (id: string) => SHORT[id] ?? id;
export const label = (id: string) => `${num(id)} ${short(id)}`;
