const path = require('path')
const Sequelize = require('sequelize')
const { Umzug, SequelizeStorage } = require('umzug')
const { DATABASE_URL } = require('./config')

const useSsl = process.env.DB_SSL === 'true'

const sequelize = new Sequelize(DATABASE_URL, {
  dialectOptions: 
  useSsl ? { ssl: { require: true, rejectUnauthorized: false } } : {},
  logging: false,
})

const migrator = new Umzug({
  migrations: { glob: path.join(__dirname, '../migrations/*.js') },
  storage: new SequelizeStorage({ sequelize, tableName: 'migrations' }),
  context: sequelize.getQueryInterface(),
  logger: console,
})

const runMigrations = async () => {
  const migrations = await migrator.up()
  if (migrations.length) {
    console.log('Migrations up to date', { files: migrations.map((mig) => mig.name) })
  }
}

const connectToDatabase = async () => {
  try {
    await sequelize.authenticate()
    console.log('connected to the database')
  } catch (err) {
    console.log('failed to connect to the database')
    return process.exit(1)
  }
  // sync() creates any missing tables; migrations change existing ones
  await sequelize.sync()
  await runMigrations()
  return null
}


module.exports = { connectToDatabase, sequelize }
