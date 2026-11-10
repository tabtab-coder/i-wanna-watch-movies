const { DataTypes } = require('sequelize')

module.exports = {
  up: async ({ context: queryInterface }) => {
    const existing = await queryInterface.describeTable('films')
    if (!existing.year) {
      await queryInterface.addColumn('films', 'year', { type: DataTypes.INTEGER })
    }
  },
  down: async ({ context: queryInterface }) => {
    await queryInterface.removeColumn('films', 'year')
  },
}
