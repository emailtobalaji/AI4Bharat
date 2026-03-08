import { Check } from 'lucide-react'

const stages = [
  { key: 'INTAKE', label: 'Data Collection', number: 1 },
  { key: 'ELIGIBILITY', label: 'Eligibility Check', number: 2 },
  { key: 'STACKING', label: 'Benefit Calculation', number: 3 },
  { key: 'DOCUMENT', label: 'Documents', number: 4 },
  { key: 'COMPLETE', label: 'Results', number: 5 }
]

// Legacy stage mapping for backward compatibility
const stageMapping = {
  'GREETING': 'INTAKE',
  'LOCATION': 'INTAKE',
  'FAMILY_MEMBERS': 'INTAKE',
  'MEMBER_DETAILS': 'INTAKE',
  'HOUSEHOLD_INCOME': 'INTAKE',
  'ASSETS': 'INTAKE',
  'DOCUMENTS': 'INTAKE',
  'CONFIRMATION': 'INTAKE',
  'SCHEME_RETRIEVAL': 'INTAKE',
  'LOGIC': 'ELIGIBILITY',
  'STRATEGIST': 'STACKING',
  'DOC_OPTIMIZER': 'DOCUMENT',
  'EXPLANATION': 'COMPLETE',
  'OUTPUT': 'COMPLETE'
}

function ProgressIndicator({ stage, progress }) {
  // Map legacy stages to new stages
  const normalizedStage = stageMapping[stage] || stage
  const currentIndex = stages.findIndex((s) => s.key === normalizedStage)

  return (
    <div className="bg-white rounded-xl p-4 shadow-card">
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm font-medium text-text-dark">Progress</span>
        <span className="text-sm text-text-muted">{progress}%</span>
      </div>

      {/* Progress Bar */}
      <div className="h-2 bg-gray-100 rounded-full mb-4 overflow-hidden">
        <div
          className="h-full bg-primary-orange rounded-full transition-all duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Steps */}
      <div className="flex items-center justify-between">
        {stages.map((s, index) => {
          const isCompleted = index < currentIndex
          const isActive = index === currentIndex
          const isPending = index > currentIndex

          return (
            <div key={s.key} className="flex items-center">
              {/* Step Circle */}
              <div className="progress-step">
                <div
                  className={`progress-step-circle ${
                    isCompleted ? 'completed' : isActive ? 'active' : 'pending'
                  }`}
                >
                  {isCompleted ? (
                    <Check size={14} />
                  ) : (
                    <span>{s.number}</span>
                  )}
                </div>
                <span className={`text-xs mt-1 ${
                  isActive ? 'text-primary-orange font-medium' : 'text-text-muted'
                }`}>
                  {s.label}
                </span>
              </div>

              {/* Connector Line */}
              {index < stages.length - 1 && (
                <div
                  className={`progress-line w-8 sm:w-12 md:w-16 mx-1 ${
                    isCompleted ? 'completed' : isActive ? 'active' : 'pending'
                  }`}
                />
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

export default ProgressIndicator
