export const JOBS = {
  mystery: {
    key: 'mystery', game: 'Midnight Mansion', building: 'Detective Agency', profession: 'Detective', emoji: '🕵️',
    rules: 'Question 5 suspects, search 4 rooms, then accuse the killer and the weapon.',
    color: '#4b3f8f',
    card: {
      does: 'Detectives collect evidence, interview witnesses and check every alibi before they decide who is responsible. They write careful notes, because a case can go to court.',
      subjects: ['Reading', 'Writing', 'Logic', 'Science (forensics)'],
      fact: 'Fingerprints form before you are born, and no two people have the same ones, not even identical twins.',
      skills: ['Asking good questions', 'Spotting evidence', 'Checking before acting'],
    },
  },
  kitchen: {
    key: 'kitchen', game: 'Fridge Wars', building: 'Fridge Wars Kitchen', profession: 'Head Chef', emoji: '🍳',
    rules: 'Pick leftovers, tell the crew about allergies, and serve a safe dish the critic loves.',
    color: '#e8590c',
    card: {
      does: 'Head chefs plan menus, lead a kitchen team, taste everything, and keep food safe, especially for customers with allergies.',
      subjects: ['Maths (measuring)', 'Science (nutrition)', 'Health'],
      fact: 'Restaurants in many countries must list common allergens like peanuts, milk and eggs, because a tiny amount can make some people very sick.',
      skills: ['Food safety', 'Teamwork', 'Using feedback'],
    },
  },
  quiz: {
    key: 'quiz', game: 'Quiz Showdown', building: 'Gigsy TV Studio', profession: 'TV Producer', emoji: '📺',
    rules: 'Pick the episode topic, go live, and make the right call before the clock runs out.',
    color: '#c2255c',
    card: {
      does: 'TV producers plan each show, guide the host, work with researchers who check facts, and keep everything running on time during a live broadcast.',
      subjects: ['General knowledge', 'Reading', 'Media literacy'],
      fact: 'Big quiz shows have researchers who check every question against more than one trusted source before it goes on air.',
      skills: ['Fact-checking', 'Decisions under pressure', 'Planning a show'],
    },
  },
} as const

export type GameKey = keyof typeof JOBS
export const GAME_KEYS: GameKey[] = ['mystery', 'kitchen', 'quiz']

export const NEXT_DISTRICT = [
  { id: 'doctor', name: 'Doctor', building: 'Hospital', emoji: '🏥' },
  { id: 'mechanic', name: 'Mechanic', building: 'Garage', emoji: '🔧' },
  { id: 'firefighter', name: 'Firefighter', building: 'Fire Station', emoji: '🚒' },
]
