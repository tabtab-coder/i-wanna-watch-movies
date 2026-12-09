const path = require('path')
require('dotenv').config({ path: path.join(__dirname, '../.env') })

module.exports = {
  DATABASE_URL: process.env.DATABASE_URL,
  PORT: process.env.PORT || 3001,
  TMDB_TOKEN: process.env.TMDB_TOKEN,
}