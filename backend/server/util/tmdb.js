const { TMDB_TOKEN } = require('./config')

const BASE_URL = 'https://api.themoviedb.org/3'
const IMAGE_BASE_URL = 'https://image.tmdb.org/t/p/'

const tmdbGetMovie = async (path, params = {}) => {
  const url = new URL(BASE_URL + path)
  for (const [key, value] of Object.entries(params)) {
    if (value != null) url.searchParams.set(key, value)
  }
  const options = {
    headers: { accept: 'application/json', Authorization: `Bearer ${TMDB_TOKEN}` },
  }
  const res = await fetch(url, options)
  if (!res.ok) throw new Error(`TMDB ${res.status} for ${path}`)
  return res.json()
}

const searchFilm = async (title, year) => {
  const data = await tmdbGetMovie('/search/movie', { query: title, year })
  const movie = data.results[0]
  if (!movie) return null
  if (movie.id == null || movie.id === '') throw new Error('getFilmDetails: id is required')
  const movieDetails = await tmdbGetMovie(`/movie/${movie.id}`)
  // const details = await tmdbGetDetails('/movie/', movie.id)
  return {
    tmdb_id: movie.id,
    posterUrl: movie.poster_path ? `${IMAGE_BASE_URL}w500${movie.poster_path}` : null,
    runtime: movieDetails.runtime,
    score: movie.vote_count ? movie.vote_average : null,
    popularity : movieDetails.popularity,
    vote_average: movie.vote_average,
    vote_count: movie.vote_count,
  }
}


module.exports = { searchFilm, IMAGE_BASE_URL }
