const { sequelize, connectToDatabase } = require('../util/db')
const { fetchMissingTmdbData } = require('../services/tmdbSync')

const main = async () => {
  await connectToDatabase()
  await fetchMissingTmdbData()
  await sequelize.close()
}

main()
