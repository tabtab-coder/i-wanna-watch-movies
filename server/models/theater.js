const { Model, DataTypes } = require('sequelize')
const { sequelize } = require('../util/db')

class Theater extends Model {}
Theater.init(
  {
    id: {
      type: DataTypes.INTEGER,
      primaryKey: true,
      autoIncrement: true,
    },
    name: {
      type: DataTypes.TEXT,
      allowNull: false,
      unique: true,
    },
    url: {
      type: DataTypes.TEXT,
    },
    color: {
      type: DataTypes.TEXT,
    },
  },
  {
    sequelize,
    underscored: true,
    timestamps: false,
    modelName: 'theater',
  }
)

module.exports = Theater