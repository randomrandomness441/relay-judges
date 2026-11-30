import { useNavigate } from 'react-router-dom'
import { homePath } from '../../lib/demoFlag'
import { useAction } from '../../lib/live'
import { stopSpeaking } from '../../lib/speech'

export function PauseButton({ dayId, studentId }: { dayId: number; studentId: string }) {
  const navigate = useNavigate()
  const { act } = useAction()
  return (
    <button className="s-pause" onClick={async () => {
      stopSpeaking()
      await act(`/session/${dayId}/pause`)
      navigate(homePath(studentId))
    }}>Pause</button>
  )
}
