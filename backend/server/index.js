const express = require('express')
const cors = require('cors');
const app = express()

// Allow requests specifically from your frontend port
app.use(cors({
  origin: 'http://localhost:5173'
}));


const { PORT } = require('./util/config')
const { sequelize, connectToDatabase } = require('./util/db')

const theatersRouter = require('./controllers/theaters')
const filmsRouter = require('./controllers/films')
const listingsRouter = require('./controllers/listings')
const showtimesRouter = require('./controllers/showtimes')

app.use(express.json())

app.use('/api/theaters', theatersRouter)
app.use('/api/films', filmsRouter)
app.use('/api/listings', listingsRouter)
app.use('/api/showtimes', showtimesRouter)

const start = async () => {
  await connectToDatabase()
  app.listen(PORT, () => {
    console.log(`Server running on port ${PORT}`)
  })
}

start()