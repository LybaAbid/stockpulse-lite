// A row of small highlight tiles, shared by the chart sections.
function StatTiles({ tiles }) {
  return (
    <div className="tile-grid fade-in">
      {tiles.map((tile) => (
        <div className="tile" key={tile.label} style={{ '--tile': tile.color }}>
          <span className="tile-icon">{tile.icon}</span>
          <span className="tile-label">{tile.label}</span>
          <strong>{tile.value}</strong>
          <span className="tile-note">{tile.note}</span>
        </div>
      ))}
    </div>
  )
}

export default StatTiles