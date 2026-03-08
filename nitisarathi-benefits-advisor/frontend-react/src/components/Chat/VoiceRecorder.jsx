import { useState, useEffect } from 'react'
import { Mic, MicOff, X } from 'lucide-react'
import { audioService } from '../../services/audioService'
import { transcribeAudio } from '../../services/api'

function VoiceRecorder({ isRecording, onStart, onStop, onCancel, language, disabled }) {
  const [error, setError] = useState(null)
  const [recordingTime, setRecordingTime] = useState(0)

  useEffect(() => {
    let interval
    if (isRecording) {
      interval = setInterval(() => {
        setRecordingTime((prev) => prev + 1)
      }, 1000)
    } else {
      setRecordingTime(0)
    }
    return () => clearInterval(interval)
  }, [isRecording])

  const handleStartRecording = async () => {
    try {
      setError(null)
      await audioService.startRecording()
      onStart()
    } catch (err) {
      setError('Microphone access denied')
      console.error('Recording error:', err)
    }
  }

  const handleStopRecording = async () => {
    try {
      const result = await audioService.stopRecording()

      // Send to transcription API
      const transcription = await transcribeAudio(result.base64, language, result.format)
      onStop(transcription.text)
    } catch (err) {
      setError('Transcription failed')
      console.error('Transcription error:', err)
      onStop('')
    }
  }

  const handleCancel = () => {
    audioService.cancelRecording()
    onCancel()
  }

  const formatTime = (seconds) => {
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  if (isRecording) {
    return (
      <div className="flex items-center gap-2">
        {/* Cancel button */}
        <button
          type="button"
          onClick={handleCancel}
          className="w-10 h-10 bg-gray-100 text-text-muted rounded-full flex items-center justify-center hover:bg-gray-200 transition-colors"
        >
          <X size={18} />
        </button>

        {/* Recording timer */}
        <div className="px-3 py-1 bg-error/10 text-error rounded-full text-sm font-medium flex items-center gap-2">
          <span className="w-2 h-2 bg-error rounded-full animate-pulse" />
          {formatTime(recordingTime)}
        </div>

        {/* Stop button */}
        <button
          type="button"
          onClick={handleStopRecording}
          className="w-12 h-12 bg-error text-white rounded-xl flex items-center justify-center hover:bg-red-600 transition-colors animate-pulse"
        >
          <MicOff size={20} />
        </button>
      </div>
    )
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={handleStartRecording}
        disabled={disabled}
        className="w-12 h-12 bg-gray-100 text-text-muted rounded-xl flex items-center justify-center
                   hover:bg-gray-200 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        title="Record voice message"
      >
        <Mic size={20} />
      </button>

      {error && (
        <div className="absolute bottom-full left-0 mb-2 px-3 py-1 bg-error text-white text-xs rounded whitespace-nowrap">
          {error}
        </div>
      )}
    </div>
  )
}

export default VoiceRecorder
