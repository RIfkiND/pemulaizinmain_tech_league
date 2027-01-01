import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AiProviderSettingsForm } from '../components/features/settings/AiProviderSettingsForm'
import { SettingsGovernanceSection } from '../components/features/settings/SettingsGovernanceSection'
import { PageHeader } from '../components/shared/PageHeader'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { Select } from '../components/ui/Select'
import { buttonStyles } from '../lib/buttonStyles'
import {
  aiProviderConfigMock,
  DEMO_USER_ROLE_LABELS,
  demoUsers,
} from '../mocks/perlicaMocks'

export function SettingsPage() {
  const [activeUserId, setActiveUserId] = useState<string>(demoUsers[0]?.id ?? 'usr-owner-01')

  const activeUser = demoUsers.find((user) => user.id === activeUserId) ?? demoUsers[0]
  const activeRoleLabel = activeUser
    ? (DEMO_USER_ROLE_LABELS[activeUser.id] ?? activeUser.role)
    : 'Owner'
  const canEdit = activeUser?.role === 'owner' || activeUser?.role === 'approver'

  return (
    <div className="page-content">
      <PageHeader
        actions={
          <Link className={buttonStyles('secondary')} to="/audit">
            View audit trail
          </Link>
        }
        description="Configure Primary (Google Gemini) and Fallback (Groq) LLM routing, execution guardrails, and RBAC permissions for UD Berkah Jaya Distribusi."
        eyebrow="Administration"
        title="AI Provider & Workspace Settings"
      />

      <Card>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="w-full max-w-sm">
            <Select
              id="settings-active-demo-user"
              label="Active demo operator (RBAC preview)"
              onChange={(event) => setActiveUserId(event.currentTarget.value)}
              value={activeUserId}
            >
              {demoUsers.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.displayName}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-[var(--text-secondary)]">Edit access:</span>
            <Badge tone={canEdit ? 'positive' : 'info'}>
              {canEdit ? `${activeRoleLabel} (Can edit)` : `${activeRoleLabel} (Read only)`}
            </Badge>
          </div>
        </div>
      </Card>

      <AiProviderSettingsForm
        activeRoleLabel={activeRoleLabel}
        canEdit={canEdit}
        initialConfig={aiProviderConfigMock}
      />

      <SettingsGovernanceSection
        roleLabels={DEMO_USER_ROLE_LABELS}
        users={demoUsers}
      />
    </div>
  )
}
