import { useState, useCallback } from 'react'
import { IndianRupee, FileText, Download, RefreshCw, ChevronDown, ChevronUp, AlertTriangle, CheckCircle, Clock, FileCheck } from 'lucide-react'
import StatusBadge from '../Common/StatusBadge'
import DocumentUploadButton from './DocumentUploadButton'

function ResultsDashboard({ results, onStartOver, sessionId }) {
  const [expandedScheme, setExpandedScheme] = useState(null)
  const [activeTab, setActiveTab] = useState('schemes')
  const [uploadedDocs, setUploadedDocs] = useState({})
  const usePlaceholderUpload = true

  if (!results) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <p className="text-text-muted">Loading results...</p>
      </div>
    )
  }

  // Handle both old and new result formats
  const finalSchemes = results.final_schemes || results.eligibility_result?.eligible_schemes || []
  const nearMissSchemes = results.near_miss_schemes || results.eligibility_result?.near_miss_schemes || []
  const alternateSchemes = results.alternate_schemes || results.eligibility_result?.alternate_schemes || []
  const totalBenefit = results.total_benefit || results.roadmap?.total_benefit?.grand_total || 0
  const documentsRequired = results.documents_required || results.documents?.documents_required || []
  const roadmapSteps = results.roadmap_steps || results.roadmap?.steps || []
  const applicationPlan = results.application_plan || results.roadmap?.application_plan || []
  const benefitBreakdown = results.benefit_breakdown || {}
  const optimizationSummary = results.optimization_summary || {}
  const explanation = results.explanation || results.documents?.summary || ''
  const familyMembers = results.profile?.family_members || []
  const headMember = familyMembers.find((m) => m.relationship === 'self') || familyMembers[0] || null
  const otherMembers = familyMembers.filter((m, i) => {
    if (!headMember) return true
    return i !== familyMembers.indexOf(headMember)
  })

  const formatCurrency = (amount) => {
    if (!amount) return '0'
    if (amount >= 100000) {
      return `${(amount / 100000).toFixed(1)}L`
    }
    if (amount >= 1000) {
      return `${(amount / 1000).toFixed(0)}K`
    }
    return amount?.toLocaleString('en-IN') || '0'
  }

  // Helper to get document type key from document object
  const getDocumentTypeKey = (doc) => {
    if (typeof doc === 'string') {
      return doc.toLowerCase().replace(/\s+/g, '_')
    }
    return doc.doc_type || doc.name?.toLowerCase().replace(/\s+/g, '_') || `doc_${Math.random()}`
  }

  // Handle upload completion callback
  const handleUploadComplete = useCallback((docType, result) => {
    setUploadedDocs(prev => ({
      ...prev,
      [docType]: {
        status: 'uploaded',
        files: result.files || [],
        uploadedAt: new Date().toISOString()
      }
    }))
  }, [])

  // Check if a document has been uploaded
  const isDocumentUploaded = (docType) => {
    return uploadedDocs[docType]?.status === 'uploaded'
  }

  const normalizedNearMissSchemes = nearMissSchemes
    .filter((scheme) => (scheme?.scheme_name || scheme?.name))
    .map((scheme) => {
      const steps = Array.isArray(scheme?.how_to_qualify)
        ? scheme.how_to_qualify.filter(Boolean)
        : (scheme?.how_to_qualify ? [scheme.how_to_qualify] : [])
      const docs = Array.isArray(scheme?.required_documents)
        ? scheme.required_documents.filter(Boolean)
        : []
      return {
        schemeName: scheme.scheme_name || scheme.name,
        score: scheme.near_miss_score,
        reason: scheme.missing_requirement || scheme.reasoning || 'Some criteria are still pending',
        steps,
        requiredDocuments: docs,
        visitOffice: scheme.visit_office || 'Nearest CSC / Gram Panchayat office',
        applyOnline: scheme.apply_online
      }
    })

  const normalizedAlternates = alternateSchemes
    .filter((scheme) => scheme?.scheme_name)
    .map((scheme) => ({
      schemeName: scheme.scheme_name,
      category: scheme.category || 'general',
      message: scheme.message || 'Can be explored based on your profile',
      type: scheme.type || 'near_miss'
    }))

  return (
    <div className="flex-1 overflow-y-auto p-6">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-success/10 rounded-full mb-4">
            <CheckCircle size={32} className="text-success" />
          </div>
          <h1 className="text-2xl font-bold text-text-dark mb-2">
            Your Eligibility Results
          </h1>
          <p className="text-text-muted">
            Based on the information you provided
          </p>
        </div>

        {(benefitBreakdown?.annual_cash || optimizationSummary?.selected_count != null) && (
          <div className="bg-white rounded-xl shadow-card p-4 mb-8">
            <h2 className="text-lg font-semibold text-text-dark mb-2">Benefit Optimization Summary</h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
              <div className="bg-bg-cream rounded-lg p-3">
                <p className="text-text-muted">Annual Cash</p>
                <p className="font-semibold text-text-dark">Rs. {(benefitBreakdown.annual_cash || 0).toLocaleString('en-IN')}</p>
              </div>
              <div className="bg-bg-cream rounded-lg p-3">
                <p className="text-text-muted">One-time Benefit</p>
                <p className="font-semibold text-text-dark">Rs. {(benefitBreakdown.one_time || 0).toLocaleString('en-IN')}</p>
              </div>
              <div className="bg-bg-cream rounded-lg p-3">
                <p className="text-text-muted">Alternatives Dropped</p>
                <p className="font-semibold text-text-dark">{optimizationSummary.dropped_count || 0}</p>
              </div>
            </div>
          </div>
        )}

        {/* Summary Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
          {/* Total Benefit */}
          <div className="bg-primary-orange text-white rounded-xl p-6">
            <p className="text-white/80 text-sm mb-1">Total Annual Benefit</p>
            <div className="flex items-center gap-1">
              <IndianRupee size={28} />
              <span className="text-3xl font-bold">{formatCurrency(totalBenefit)}</span>
            </div>
          </div>

          {/* Eligible Schemes */}
          <div className="bg-white rounded-xl shadow-card p-6">
            <p className="text-text-muted text-sm mb-1">Eligible Schemes</p>
            <span className="text-3xl font-bold text-success">{finalSchemes.length}</span>
          </div>

          {/* Documents Needed */}
          <div className="bg-white rounded-xl shadow-card p-6">
            <p className="text-text-muted text-sm mb-1">Documents Needed</p>
            <span className="text-3xl font-bold text-primary-orange">{documentsRequired.length}</span>
          </div>
        </div>

        {/* Family Graph quick view (always visible) */}
        {familyMembers.length > 0 && (
          <section className="mb-8">
            <h2 className="text-lg font-semibold text-text-dark mb-4">Family Graph</h2>
            <div className="bg-white rounded-xl shadow-card p-4">
              <div className="flex flex-wrap gap-3">
                {familyMembers.map((member, idx) => (
                  <div
                    key={`${member.name || 'member'}-${idx}`}
                    className={`px-3 py-2 rounded-lg border text-sm ${
                      member.relationship === 'self'
                        ? 'bg-primary-orange/10 border-primary-orange/30'
                        : 'bg-bg-cream border-border-light'
                    }`}
                  >
                    <p className="font-medium text-text-dark">{member.name || `Member ${idx + 1}`}</p>
                    <p className="text-xs text-text-muted">
                      {member.age ? `${member.age} yrs` : 'Age N/A'} • {member.gender || 'N/A'} • {member.relationship || 'family'}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </section>
        )}

        {/* Action Buttons */}
        <div className="flex flex-wrap gap-3 mb-8">
          {results.documents?.benefit_card_url && (
            <a
              href={results.documents.benefit_card_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-primary flex items-center gap-2"
            >
              <Download size={18} />
              Download Benefit Card
            </a>
          )}
          {results.documents?.roadmap_pdf_url && (
            <a
              href={results.documents.roadmap_pdf_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-secondary flex items-center gap-2"
            >
              <FileText size={18} />
              Download Roadmap
            </a>
          )}
          <button onClick={onStartOver} className="btn-ghost flex items-center gap-2">
            <RefreshCw size={18} />
            Start Over
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-border-light mb-6">
          <button
            onClick={() => setActiveTab('schemes')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === 'schemes'
                ? 'border-primary-orange text-primary-orange'
                : 'border-transparent text-text-muted hover:text-text-dark'
            }`}
          >
            Eligible Schemes ({finalSchemes.length})
          </button>
          <button
            onClick={() => setActiveTab('documents')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === 'documents'
                ? 'border-primary-orange text-primary-orange'
                : 'border-transparent text-text-muted hover:text-text-dark'
            }`}
          >
            Documents ({documentsRequired.length})
          </button>
          <button
            onClick={() => setActiveTab('roadmap')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === 'roadmap'
                ? 'border-primary-orange text-primary-orange'
                : 'border-transparent text-text-muted hover:text-text-dark'
            }`}
          >
            Roadmap ({roadmapSteps.length})
          </button>
          <button
            onClick={() => setActiveTab('family')}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === 'family'
                ? 'border-primary-orange text-primary-orange'
                : 'border-transparent text-text-muted hover:text-text-dark'
            }`}
          >
            Family Graph ({familyMembers.length})
          </button>
        </div>

        {/* Tab Content */}
        {activeTab === 'schemes' && (
          <>
            <section className="mb-6">
              <div className="bg-bg-cream border border-border-light rounded-xl p-4">
                <p className="text-sm text-text-dark">
                  <span className="font-semibold">Easy Apply Check:</span> Upload your available documents in the
                  <span className="font-semibold"> Documents </span>
                  tab to quickly see readiness for each scheme.
                </p>
              </div>
            </section>

            {/* Eligible Schemes */}
            {finalSchemes.length > 0 && (
              <section className="mb-8">
                <h2 className="text-lg font-semibold text-text-dark mb-4 flex items-center gap-2">
                  <span className="w-3 h-3 bg-success rounded-full" />
                  Eligible Schemes
                </h2>
                <div className="space-y-3">
                  {finalSchemes.map((scheme, index) => (
                    <div
                      key={scheme.scheme_id || index}
                      className="bg-white rounded-xl shadow-card overflow-hidden"
                    >
                      <button
                        onClick={() => setExpandedScheme(expandedScheme === scheme.scheme_id ? null : scheme.scheme_id)}
                        className="w-full p-4 flex items-center justify-between text-left"
                      >
                        <div className="flex items-center gap-4">
                          <div className="w-10 h-10 bg-success/10 rounded-full flex items-center justify-center">
                            <IndianRupee size={20} className="text-success" />
                          </div>
                          <div>
                            <h3 className="font-semibold text-text-dark">
                              {scheme.name || scheme.scheme_name}
                            </h3>
                            <p className="text-sm text-text-muted">
                              Benefit: Rs. {(scheme.benefit_amount || 0).toLocaleString('en-IN')}
                              {scheme.benefit_frequency && ` / ${scheme.benefit_frequency.toLowerCase()}`}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-3">
                          <StatusBadge variant="success">Eligible</StatusBadge>
                          {expandedScheme === scheme.scheme_id ? (
                            <ChevronUp size={20} className="text-text-muted" />
                          ) : (
                            <ChevronDown size={20} className="text-text-muted" />
                          )}
                        </div>
                      </button>
                      {expandedScheme === scheme.scheme_id && (
                        <div className="px-4 pb-4 border-t border-border-light">
                          <div className="pt-4 grid grid-cols-2 gap-4">
                            <div>
                              <p className="text-sm text-text-muted">Applicant</p>
                              <p className="text-text-dark">
                                {scheme.applicant || scheme.matched_member || 'Head of Household'}
                              </p>
                            </div>
                            <div>
                              <p className="text-sm text-text-muted">Category</p>
                              <p className="text-text-dark capitalize">
                                {scheme.category || 'General'}
                              </p>
                            </div>
                            <div className="col-span-2">
                              <p className="text-sm text-text-muted mb-1">Where to Apply</p>
                              <p className="text-sm text-text-dark">
                                {scheme.application?.offline_office || 'Nearest CSC / Gram Panchayat office'}
                              </p>
                              {scheme.application?.portal && (
                                <a
                                  href={scheme.application.portal}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-sm text-primary-orange underline"
                                >
                                  Apply Online
                                </a>
                              )}
                            </div>
                            {scheme.reasoning && (
                              <div className="col-span-2">
                                <p className="text-sm text-text-muted mb-1">Why You Qualify</p>
                                <p className="text-sm text-text-dark">{scheme.reasoning}</p>
                              </div>
                            )}
                            <div className="col-span-2">
                              <p className="text-sm text-text-muted mb-2">Required Documents</p>
                              <div className="flex flex-wrap gap-2">
                                {(scheme.required_documents || scheme.documents_required || []).map((doc, i) => (
                                  <span key={i} className="badge-gray">
                                    {typeof doc === 'string' ? doc : doc.name || doc.doc_type}
                                  </span>
                                ))}
                              </div>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {finalSchemes.length > 0 && (
              <section className="mb-8">
                <h2 className="text-lg font-semibold text-text-dark mb-4 flex items-center gap-2">
                  <FileText size={20} className="text-primary-orange" />
                  Apply Links and Required Documents (All Schemes)
                </h2>
                <div className="bg-white rounded-xl shadow-card overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-bg-cream">
                      <tr>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Scheme</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Where to Apply</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Online Link</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Documents Required</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Upload</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-light">
                      {(applicationPlan.length > 0 ? applicationPlan : finalSchemes).map((scheme, index) => {
                        const docs = (scheme.required_documents || scheme.documents_required || [])
                          .map((doc) => (typeof doc === 'string' ? doc : doc.name || doc.doc_type))
                          .filter(Boolean)
                        return (
                          <tr key={`${scheme.scheme_id || 'scheme'}-${index}`}>
                            <td className="px-4 py-3 text-text-dark font-medium">
                              {scheme.name || scheme.scheme_name}
                            </td>
                            <td className="px-4 py-3 text-text-muted">
                              {scheme.visit_office || scheme.application?.offline_office || 'Nearest CSC / Gram Panchayat office'}
                            </td>
                            <td className="px-4 py-3 text-text-muted">
                              {(scheme.apply_online || scheme.application?.portal) ? (
                                <a
                                  href={scheme.apply_online || scheme.application?.portal}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-primary-orange underline"
                                >
                                  Open portal
                                </a>
                              ) : (
                                'Not available'
                              )}
                            </td>
                            <td className="px-4 py-3 text-text-muted">
                              {docs.length > 0 ? docs.join(', ') : 'As per scheme office checklist'}
                            </td>
                            <td className="px-4 py-3 text-text-muted">
                              <button
                                type="button"
                                disabled
                                className="px-3 py-2 rounded-lg bg-gray-100 text-text-muted text-xs font-medium cursor-not-allowed"
                              >
                                Upload (Coming soon)
                              </button>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {/* Auto-show near-miss guidance table without requiring follow-up question */}
            <section className="mb-8">
              <h2 className="text-lg font-semibold text-text-dark mb-4 flex items-center gap-2">
                <AlertTriangle size={20} className="text-warning" />
                You Can Become Eligible for More Schemes
              </h2>
              {normalizedNearMissSchemes.length === 0 ? (
                <div className="bg-white rounded-xl shadow-card p-6 text-sm text-text-muted">
                  You are already matched with currently actionable schemes. Keep your documents verified at CSC/Panchayat to unlock more when new criteria are met.
                </div>
              ) : (
                <div className="bg-white rounded-xl shadow-card overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-bg-cream">
                      <tr>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Scheme</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Readiness</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Required Documents</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Visit / Apply</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">What To Do Next</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-light">
                      {normalizedNearMissSchemes.map((scheme, index) => (
                        <tr key={`${scheme.schemeName}-${index}`}>
                          <td className="px-4 py-3 text-text-dark font-medium">{scheme.schemeName}</td>
                          <td className="px-4 py-3 text-text-muted">
                            {scheme.score != null ? `${Math.round((scheme.score || 0) * 100)}%` : 'In progress'}
                          </td>
                          <td className="px-4 py-3 text-text-muted">
                            {scheme.requiredDocuments.length > 0 ? scheme.requiredDocuments.join(', ') : 'As per scheme office checklist'}
                          </td>
                          <td className="px-4 py-3 text-text-muted">
                            <div>{scheme.visitOffice}</div>
                            {scheme.applyOnline && (
                              <a href={scheme.applyOnline} target="_blank" rel="noopener noreferrer" className="text-primary-orange underline">
                                Online portal
                              </a>
                            )}
                          </td>
                          <td className="px-4 py-3 text-text-dark">
                            {scheme.steps.length > 0 ? scheme.steps.join('; ') : 'No additional action available right now'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {normalizedAlternates.length > 0 && (
              <section className="mb-8">
                <h2 className="text-lg font-semibold text-text-dark mb-4">More Schemes You Can Explore</h2>
                <div className="bg-white rounded-xl shadow-card overflow-x-auto">
                  <table className="min-w-full text-sm">
                    <thead className="bg-bg-cream">
                      <tr>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Scheme</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Category</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Status</th>
                        <th className="px-4 py-3 text-left font-semibold text-text-dark">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-light">
                      {normalizedAlternates.map((alt, index) => (
                        <tr key={`${alt.schemeName}-${index}`}>
                          <td className="px-4 py-3 text-text-dark font-medium">{alt.schemeName}</td>
                          <td className="px-4 py-3 text-text-muted capitalize">{alt.category}</td>
                          <td className="px-4 py-3 text-text-muted">{alt.type === 'eligible_now' ? 'Eligible Now' : 'Near Eligible'}</td>
                          <td className="px-4 py-3 text-text-dark">{alt.message}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

          </>
        )}

        {activeTab === 'documents' && (
          <section className="mb-8">
            <h2 className="text-lg font-semibold text-text-dark mb-4 flex items-center gap-2">
              <FileCheck size={20} className="text-primary-orange" />
              Documents Checklist
            </h2>
            <p className="text-sm text-text-muted mb-4">
              Upload your documents to proceed with your application. Accepted formats: PDF, JPG, PNG (max 5MB each).
            </p>
            <div className="bg-white rounded-xl shadow-card divide-y divide-border-light">
              {documentsRequired.map((doc, index) => {
                const docType = getDocumentTypeKey(doc)
                const uploaded = isDocumentUploaded(docType)
                const uploadInfo = uploadedDocs[docType]

                return (
                  <div key={index} className="p-4 flex items-center justify-between">
                    <div className="flex items-center gap-3 flex-1">
                      <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                        uploaded ? 'bg-success/10' : doc.status === 'available' ? 'bg-success/10' : 'bg-warning/10'
                      }`}>
                        {uploaded || doc.status === 'available' ? (
                          <CheckCircle size={16} className="text-success" />
                        ) : (
                          <FileText size={16} className="text-warning" />
                        )}
                      </div>
                      <div className="flex-1">
                        <p className="font-medium text-text-dark">
                          {doc.display_name || doc.name || doc}
                        </p>
                        {doc.schemes && doc.schemes.length > 0 && (
                          <p className="text-xs text-text-muted">
                            Required for: {doc.schemes.join(', ')}
                          </p>
                        )}
                        {uploaded && uploadInfo?.files?.length > 0 && (
                          <p className="text-xs text-success mt-1">
                            {uploadInfo.files.length} file(s) uploaded
                          </p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      {!uploaded && (
                        <StatusBadge variant={doc.mandatory ? 'error' : 'warning'}>
                          {doc.mandatory ? 'Required' : 'Recommended'}
                        </StatusBadge>
                      )}
                      {usePlaceholderUpload ? (
                        <button
                          type="button"
                          disabled
                          className="px-3 py-2 rounded-lg bg-gray-100 text-text-muted text-xs font-medium cursor-not-allowed"
                        >
                          Upload (Coming soon)
                        </button>
                      ) : (
                        sessionId && (
                          <DocumentUploadButton
                            documentType={docType}
                            sessionId={sessionId}
                            onUploadComplete={handleUploadComplete}
                            initialStatus={uploaded ? 'uploaded' : 'pending'}
                          />
                        )
                      )}
                    </div>
                  </div>
                )
              })}
            </div>

            {/* Upload Summary */}
            {Object.keys(uploadedDocs).length > 0 && (
              <div className="mt-4 bg-success/10 rounded-xl p-4">
                <div className="flex items-center gap-2 text-success">
                  <CheckCircle size={20} />
                  <span className="font-medium">
                    {Object.keys(uploadedDocs).length} of {documentsRequired.length} documents uploaded
                  </span>
                </div>
              </div>
            )}

            {/* Document Guidance */}
            {results.guidance && (
              <div className="mt-6 bg-bg-cream rounded-xl p-6">
                <h3 className="font-semibold text-text-dark mb-3">How to Get Missing Documents</h3>
                <p className="text-sm text-text-dark whitespace-pre-wrap">{results.guidance}</p>
              </div>
            )}
          </section>
        )}

        {activeTab === 'roadmap' && (
          <section className="mb-8">
            <h2 className="text-lg font-semibold text-text-dark mb-4 flex items-center gap-2">
              <Clock size={20} className="text-primary-orange" />
              Application Roadmap
            </h2>
            <div className="space-y-4">
              {roadmapSteps.map((step, index) => (
                <div key={index} className="bg-white rounded-xl shadow-card p-4">
                  <div className="flex items-start gap-4">
                    <div className="w-8 h-8 bg-primary-orange/10 rounded-full flex items-center justify-center flex-shrink-0">
                      <span className="text-sm font-bold text-primary-orange">
                        {step.step_number || index + 1}
                      </span>
                    </div>
                    <div className="flex-1">
                      <h3 className="font-semibold text-text-dark mb-1">{step.title}</h3>
                      {step.description && (
                        <p className="text-sm text-text-muted mb-2">{step.description}</p>
                      )}
                      <div className="flex flex-wrap gap-4 text-xs text-text-muted">
                        {step.applicant && (
                          <span>Applicant: {step.applicant}</span>
                        )}
                        {step.estimated_days && (
                          <span>Est. {step.estimated_days} days</span>
                        )}
                        {step.benefit_amount > 0 && (
                          <span className="text-success font-medium">
                            Rs. {step.benefit_amount.toLocaleString('en-IN')}
                          </span>
                        )}
                      </div>
                    </div>
                    <StatusBadge variant={step.status === 'completed' ? 'success' : 'info'}>
                      {step.status === 'completed' ? 'Done' : 'Pending'}
                    </StatusBadge>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {activeTab === 'family' && (
          <section className="mb-8">
            <h2 className="text-lg font-semibold text-text-dark mb-4">
              Family Graph
            </h2>
            {familyMembers.length === 0 ? (
              <div className="bg-white rounded-xl shadow-card p-6 text-sm text-text-muted">
                Family details are not available yet.
              </div>
            ) : (
              <div className="bg-white rounded-xl shadow-card p-6">
                <div className="flex flex-col items-center">
                  {headMember && (
                    <>
                      <div className="px-4 py-3 rounded-xl bg-primary-orange/10 border border-primary-orange/20 text-center mb-2 min-w-[220px]">
                        <p className="font-semibold text-text-dark">{headMember.name || 'Head of Family'}</p>
                        <p className="text-xs text-text-muted">
                          {headMember.age ? `${headMember.age} yrs` : 'Age N/A'} • {headMember.gender || 'N/A'} • {headMember.occupation || 'N/A'}
                        </p>
                        <p className="text-xs text-primary-orange font-medium mt-1">self</p>
                      </div>
                      {otherMembers.length > 0 && (
                        <div className="w-px h-6 bg-border-light mb-2" />
                      )}
                    </>
                  )}

                  {otherMembers.length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 w-full">
                      {otherMembers.map((member, idx) => (
                        <div
                          key={`${member.name || 'member'}-${idx}`}
                          className="px-4 py-3 rounded-xl bg-bg-cream border border-border-light text-center"
                        >
                          <p className="font-medium text-text-dark">{member.name || `Member ${idx + 1}`}</p>
                          <p className="text-xs text-text-muted">
                            {member.age ? `${member.age} yrs` : 'Age N/A'} • {member.gender || 'N/A'} • {member.occupation || 'N/A'}
                          </p>
                          <p className="text-xs text-primary-orange font-medium mt-1">
                            {member.relationship || 'family member'}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>
        )}

        {/* Summary Text */}
        {explanation && (
          <section className="bg-bg-cream rounded-xl p-6">
            <h2 className="text-lg font-semibold text-text-dark mb-4">Summary</h2>
            <p className="text-text-dark whitespace-pre-wrap">{explanation}</p>
          </section>
        )}
      </div>
    </div>
  )
}

export default ResultsDashboard
