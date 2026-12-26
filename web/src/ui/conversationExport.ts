import type { Message } from '../api'

export function conversationMarkdown(messages: Message[]): string {
  return [
    '# NarrativeLens : conversation',
    ...messages.map(message => {
      const sources = (message.citations || []).map(citation => `\n### ${citation.citation_label}\n\n> ${citation.text.replaceAll('\n', '\n> ')}\n`)
      const title = message.role === 'user' ? 'Question' : message.answer_kind === 'model_unavailable' ? 'Réponse impossible' : 'Réponse'
      return `## ${title}\n\n${message.content}\n${sources.join('')}`
    }),
  ].join('\n')
}

export function exportConversation(messages: Message[]) {
  const url = URL.createObjectURL(new Blob([conversationMarkdown(messages)], { type: 'text/markdown' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'narrativelens-conversation.md'
  link.click()
  URL.revokeObjectURL(url)
}
