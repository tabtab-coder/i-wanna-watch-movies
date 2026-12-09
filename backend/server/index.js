const express = require('express')
const cors = require('cors');
const app = express()
const { PORT } = require('./util/config')

// Allow requests specifically from your frontend port
app.use(cors({
  origin: process.env.FRONTEND_URL ?? 'http://localhost:5173'
}));

app.use((req, res, next) => {
  if (req.method === 'GET' || req.method === 'HEAD') return next()
  res.status(405).json({ error: 'This API is read-only' })
})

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