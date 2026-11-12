  const { searchFilm } = require('./tmdb')

  const cases = [
    ['Black Swan', 2010],
    ['Black Swan', null],
    ['Nosferatu', 2024],
    ['48 Hour Film Project', null],
  ]

  const main = async () => {
    for (const [title, year] of cases) {
      console.log(title, year, '→', await searchFilm(title, year))
    }
  }

  main()