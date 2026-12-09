const { Film } = require('../models')
const { searchFilm } = require('../util/tmdb')

const fetchMissingTmdbData = async () => {
  const films = await Film.findAll({ where: { vote_count: null } })

  let matched = 0
  for (const film of films) {
    try {
      const match = await searchFilm(film.title, film.year)
      if (match) {
        await film.update(match)
        matched += 1
      }
    } catch (error) {
      console.log(`TMDB lookup failed for "${film.title}": ${error.message}`)
    }
  }
  console.log(`TMDB: matched ${matched} of ${films.length} films`)
}

module.exports = { fetchMissingTmdbData }
