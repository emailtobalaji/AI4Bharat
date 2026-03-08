import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import SchemeList from '../components/Schemes/SchemeList'
import SchemeDetails from '../components/Schemes/SchemeDetails'

function BrowseSchemesPage() {
  const [selectedSchemeId, setSelectedSchemeId] = useState(null)
  const navigate = useNavigate()

  const handleSchemeSelect = (schemeId) => {
    setSelectedSchemeId(schemeId)
  }

  const handleBack = () => {
    setSelectedSchemeId(null)
  }

  const handleCheckEligibility = (schemeId) => {
    // Navigate to chat with pre-filled context
    navigate('/', { state: { checkScheme: schemeId } })
  }

  return (
    <div className="p-6">
      <div className="max-w-6xl mx-auto">
        {!selectedSchemeId && (
          <>
            <h1 className="text-2xl font-bold text-text-dark mb-2">
              Browse Government Schemes
            </h1>
            <p className="text-text-muted mb-6">
              Explore all available government schemes and benefits
            </p>
          </>
        )}

        {selectedSchemeId ? (
          <SchemeDetails
            schemeId={selectedSchemeId}
            onBack={handleBack}
            onCheckEligibility={handleCheckEligibility}
          />
        ) : (
          <SchemeList onSchemeSelect={handleSchemeSelect} />
        )}
      </div>
    </div>
  )
}

export default BrowseSchemesPage
