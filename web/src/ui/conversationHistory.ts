import type { Message } from '../api'

export const isFailure = (message: Message | undefined) => message?.answer_kind === 'model_unavailable'

/** Outages are not part of the exchange: neither they nor their question go back to the model. */
export function answeredHistory(messages: Message[]) {
  return messages
    .filter((message, index) => !isFailure(message) && !(message.role === 'user' && isFailure(messages[index + 1])))
    .slice(-12)
    .map(({ role, content }) => ({ role, content }))
}
