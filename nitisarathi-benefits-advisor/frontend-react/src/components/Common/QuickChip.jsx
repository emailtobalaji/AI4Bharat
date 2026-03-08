function QuickChip({ icon, label, onClick }) {
  return (
    <button
      onClick={onClick}
      className="flex items-center gap-2 px-4 py-2 bg-white border border-border-light rounded-full
                 text-sm text-text-dark hover:border-primary-orange hover:bg-bg-cream
                 transition-all duration-200 shadow-sm hover:shadow"
    >
      <span className="text-lg">{icon}</span>
      <span>{label}</span>
    </button>
  )
}

export default QuickChip
