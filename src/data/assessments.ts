import type { Assessment, Difficulty, Question } from '../types/domain'

function quiz(id: string, skillId: string, title: string, difficulty: Difficulty, minutes: number, questions: Question[]): Assessment {
  return { id, skillId, title, difficulty, minutes, questions }
}

export const assessments = [
  quiz('python-core', 'python', 'Python fundamentals', 'Foundation', 5, [
    { prompt: 'Which collection preserves a sequence and supports appending items?', options: ['Tuple', 'List', 'Integer', 'Frozen set'], answer: 1, explanation: 'A list is ordered and mutable. Use append() to add an item.' },
    { prompt: 'What does len([4, 4, 9]) return?', options: ['2', '9', '3', '17'], answer: 2, explanation: 'len() counts elements, including repeated values.' },
    { prompt: 'How do you handle a ValueError from a single conversion?', options: ['Use try and except ValueError', 'Add a break statement', 'Turn the value into a comment', 'Use a class decorator'], answer: 0, explanation: 'Catch the specific exception around the conversion.' },
    { prompt: 'What is the result of list(range(2, 5))?', options: ['[2, 3, 4, 5]', '[3, 4, 5]', '[2, 5]', '[2, 3, 4]'], answer: 3, explanation: 'range() includes the start and excludes the stop.' },
  ]),
  quiz('sql-core', 'sql', 'SQL query reasoning', 'Intermediate', 6, [
    { prompt: 'Which clause filters groups after aggregation?', options: ['WHERE', 'FROM', 'HAVING', 'ORDER BY'], answer: 2, explanation: 'HAVING evaluates conditions on aggregated groups.' },
    { prompt: 'Which join retains all rows from the left table?', options: ['INNER JOIN', 'LEFT JOIN', 'CROSS JOIN', 'NATURAL JOIN'], answer: 1, explanation: 'LEFT JOIN keeps unmatched left rows and fills right columns with NULL.' },
    { prompt: 'What does COUNT(column_name) exclude?', options: ['Duplicate values', 'Zeroes', 'Negative numbers', 'NULL values'], answer: 3, explanation: 'COUNT(column_name) counts rows where that expression is non-null.' },
    { prompt: 'Which clause specifies the display order?', options: ['ORDER BY', 'DISTINCT', 'GROUP BY', 'HAVING'], answer: 0, explanation: 'ORDER BY specifies the result ordering.' },
  ]),
  quiz('git-core', 'git', 'Git collaboration basics', 'Foundation', 5, [
    { prompt: 'Where does git add place changes?', options: ['Remote repository', 'Staging area', 'Release archive', 'Tag list'], answer: 1, explanation: 'Staged changes are included in the next commit.' },
    { prompt: 'Which command shows the working tree state?', options: ['git init', 'git clone', 'git status', 'git tag'], answer: 2, explanation: 'git status reports staged, unstaged and untracked changes.' },
    { prompt: 'What does a branch name represent?', options: ['A pointer to a commit', 'An access role', 'A remote server', 'A file backup'], answer: 0, explanation: 'A branch name points to a commit and moves as commits are added.' },
  ]),
  quiz('incident-core', 'incident', 'Incident response judgement', 'Advanced', 8, [
    { prompt: 'What should a handover document capture first?', options: ['Unverified attribution', 'The final root cause', 'Current impact and confirmed facts', 'Personal opinions'], answer: 2, explanation: 'Separate confirmed impact and facts from hypotheses so the next responder can act on reliable information.' },
    { prompt: 'Which action supports evidence integrity?', options: ['Edit the source file', 'Record evidence custody and changes', 'Share raw records broadly', 'Skip collection timestamps'], answer: 1, explanation: 'Custody records show who handled the evidence, when, and for what purpose.' },
    { prompt: 'What belongs in a retrospective?', options: ['Owners and follow-up actions', 'Only a list of alerts', 'A ranking of responders', 'Only the incident title'], answer: 0, explanation: 'Specific actions and owners translate lessons into measurable changes.' },
  ]),
]
