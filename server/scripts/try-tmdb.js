// Manual check for util/tmdb.js. Run from server/: node scripts/try-tmdb.js
const { searchFilm } = require('../util/tmdb')

const cases = [
  ['Black Swan', 2010],
  ['Black Swan', null],
  ['Nosferatu', 2024],
  ['48 Hour Film Project', null],
]

const main = async () => {
  for (const [title, year] of cases) {
    try {
      console.log(title, year, '→', await searchFilm(title, year))
    } catch (error) {
      console.log(title, year, '→ ERROR:', error.message)
    }
  }
}

main()
