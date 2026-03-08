import { ArrowRight, IndianRupee } from 'lucide-react'
import StatusBadge from '../Common/StatusBadge'

const categoryColors = {
  agriculture: 'badge-green',
  health: 'badge-blue',
  education: 'badge-orange',
  pension: 'bg-purple-100 text-purple-700',
  women: 'bg-pink-100 text-pink-700',
  housing: 'bg-amber-100 text-amber-700',
  employment: 'bg-cyan-100 text-cyan-700'
}

function SchemeCard({ scheme, onClick }) {
  const { scheme_id, name, name_hi, category, benefit, ministry } = scheme

  const formatAmount = (amount) => {
    if (!amount) return null
    if (amount >= 100000) {
      return `${(amount / 100000).toFixed(1)}L`
    }
    if (amount >= 1000) {
      return `${(amount / 1000).toFixed(0)}K`
    }
    return amount.toString()
  }

  const benefitAmount = formatAmount(benefit?.amount)
  const benefitMax = formatAmount(benefit?.amount_max)

  return (
    <div
      onClick={onClick}
      className="card-hover cursor-pointer group"
    >
      {/* Category Badge */}
      <div className="flex items-start justify-between mb-3">
        <span className={`badge ${categoryColors[category] || 'badge-gray'}`}>
          {category}
        </span>
        {benefit?.frequency && (
          <span className="text-xs text-text-muted capitalize">
            {benefit.frequency}
          </span>
        )}
      </div>

      {/* Scheme Name */}
      <h3 className="font-semibold text-text-dark mb-1 group-hover:text-primary-orange transition-colors">
        {name}
      </h3>
      {name_hi && (
        <p className="text-sm text-text-muted mb-3">{name_hi}</p>
      )}

      {/* Benefit Amount */}
      {(benefitAmount || benefit?.description) && (
        <div className="flex items-center gap-2 mb-3">
          {benefitAmount && (
            <div className="flex items-center text-primary-orange font-semibold">
              <IndianRupee size={16} />
              <span>
                {benefitAmount}
                {benefitMax && benefitMax !== benefitAmount && ` - ${benefitMax}`}
              </span>
            </div>
          )}
          {benefit?.type && (
            <span className="text-xs text-text-muted">
              ({benefit.type.replace('_', ' ')})
            </span>
          )}
        </div>
      )}

      {/* Description */}
      {benefit?.description && (
        <p className="text-sm text-text-muted line-clamp-2 mb-3">
          {benefit.description}
        </p>
      )}

      {/* Ministry */}
      {ministry && (
        <p className="text-xs text-text-light mb-3">{ministry}</p>
      )}

      {/* View Details */}
      <div className="flex items-center text-primary-orange text-sm font-medium group-hover:gap-2 transition-all">
        <span>View Details</span>
        <ArrowRight size={16} className="ml-1 group-hover:translate-x-1 transition-transform" />
      </div>
    </div>
  )
}

export default SchemeCard
