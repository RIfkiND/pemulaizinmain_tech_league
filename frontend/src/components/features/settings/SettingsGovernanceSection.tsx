import { useMemo, useState } from 'react'
import { formatWibDateTime } from '../../../lib/formatters'
import type { UserProfile, UserRole } from '../../../types/contracts'
import { EmptyState } from '../../shared/EmptyState'
import { Badge } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Select } from '../../ui/Select'
import { Table } from '../../ui/Table'

interface SettingsGovernanceSectionProps {
  users: UserProfile[]
  roleLabels: Record<string, string>
}

export function SettingsGovernanceSection({
  users,
  roleLabels,
}: SettingsGovernanceSectionProps) {
  const [roleFilter, setRoleFilter] = useState<'all' | UserRole>('all')

  const filteredUsers = useMemo(() => {
    if (roleFilter === 'all') return users
    return users.filter((user) => user.role === roleFilter)
  }, [roleFilter, users])

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            Workspace RBAC Directory
          </h2>
          <p className="text-sm text-[var(--text-secondary)]">
            Demo governance roles for UD Berkah Jaya Distribusi mapped to contract permissions.
          </p>
        </div>
        <div className="w-full max-w-xs">
          <Select
            id="settings-role-filter"
            label="Filter by contract role"
            onChange={(event) => setRoleFilter(event.currentTarget.value as 'all' | UserRole)}
            value={roleFilter}
          >
            <option value="all">All roles ({users.length})</option>
            <option value="owner">owner</option>
            <option value="approver">approver</option>
            <option value="accountant">accountant</option>
            <option value="viewer">viewer</option>
          </Select>
        </div>
      </div>

      {filteredUsers.length === 0 ? (
        <EmptyState
          action={
            <Button onClick={() => setRoleFilter('all')} variant="secondary">
              Show all users
            </Button>
          }
          description="No workspace members match the selected RBAC role."
          title="No matching members"
        />
      ) : (
        <Table caption="Workspace RBAC user directory">
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Email</th>
              <th scope="col">Domain Role</th>
              <th scope="col">Contract Role</th>
              <th scope="col">Joined (WIB)</th>
            </tr>
          </thead>
          <tbody>
            {filteredUsers.map((user) => (
              <tr key={user.id}>
                <td className="font-medium text-[var(--text-primary)]">{user.displayName}</td>
                <td className="text-sm text-[var(--text-secondary)]">{user.email}</td>
                <td>
                  <Badge tone="info">{roleLabels[user.id] ?? user.role}</Badge>
                </td>
                <td className="font-mono text-xs text-[var(--text-secondary)]">{user.role}</td>
                <td className="tabular-nums text-sm text-[var(--text-secondary)]">
                  {formatWibDateTime(user.createdAt)}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </Card>
  )
}
