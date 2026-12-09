const { Model, DataTypes, fn, col } = require('sequelize')
const { sequelize } = require('../util/db')

class Film extends Model {}
Film.init(
  {
    id: {
      type: DataTypes.INTEGER,
      primaryKey: true,
      autoIncrement: true,
    },
    title: {
      type: DataTypes.TEXT,
      allowNull: false,
    },
    director: {
      type: DataTypes.TEXT,
    },
    year: {
      type: DataTypes.INTEGER,
    },
    score: {
      type: DataTypes.FLOAT,
    },
    posterUrl: {
      type: DataTypes.TEXT,
    },
    popularity: {
      type: DataTypes.FLOAT,
    },
    runtime: {
      type: DataTypes.INTEGER,
    },
    tmdb_id: { 
      type: DataTypes.INTEGER,
    },
    vote_count: {
      type: DataTypes.INTEGER,
    }
  },
  {
    sequelize,
    underscored: true,
    timestamps: false,
    modelName: 'film',
    indexes: [
      { name: 'films_title_lower_unique', unique: true, fields: [fn('lower', col('title'))] },
    ],
  }
)

module.exports = Film