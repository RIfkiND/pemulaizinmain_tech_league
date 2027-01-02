import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../../../hooks/authContext'
import { formatWibDateTime } from '../../../lib/formatters'
import {
  createWorkspaceInvitation,
  fetchWorkspaceInvitations,
  fetchWorkspaceMembers,
  revokeWorkspaceInvitation,
  updateWorkspaceMemberRole,
} from '../../../lib/perlicaApi'
import type { UserRole, WorkspaceInvitation, WorkspaceMember } from '../../../types/contracts'
import { EmptyState } from '../../shared/EmptyState'
import { ErrorBanner } from '../../shared/ErrorBanner'
import { Badge, type BadgeTone } from '../../ui/Badge'
import { Button } from '../../ui/Button'
import { Card } from '../../ui/Card'
import { Input } from '../../ui/Input'
import { Select } from '../../ui/Select'
import { Skeleton } from '../../ui/Skeleton'
import { Table } from '../../ui/Table'

const INVITE_STATUS_TONE: Record<WorkspaceInvitation['status'], BadgeTone> = {
  PENDING: 'warning',
  ACCEPTED: 'positive',
  REVOKED: 'neutral',
  EXPIRED: 'critical',
}

const ALL_ASSIGNABLE_ROLES: UserRole[] = [
  'owner',
  'ops_manager',
  'finance_staff',
  'field_staff',
  'user',
]

export function TeamInvitationsSection() {
  const { getAccessToken, profile } = useAuth()
  const isOwner = profile?.primary_role === 'owner'
  const canManageTeam =
    isOwner || profile?.primary_role === 'ops_manager' || Boolean(profile?.permissions.can_manage_team)

  const [members, setMembers] = useState<WorkspaceMember[]>([])
  const [invitations, setInvitations] = useState<WorkspaceInvitation[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [copiedUrl, setCopiedUrl] = useState<string | null>(null)

  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRole, setInviteRole] = useState<Exclude<UserRole, 'user'>>('finance_staff')
  const [busyId, setBusyId] = useState<string | null>(null)

  const invitableRoles: Array<Exclude<UserRole, 'user'>> = isOwner
    ? ['owner', 'ops_manager', 'finance_staff', 'field_staff']
    : ['ops_manager', 'finance_staff', 'field_staff']

  const loadTeamData = useCallback(async () => {
    if (!canManageTeam) return
    setIsLoading(true)
    setError(null)
    try {
      const [memberRows, inviteRows] = await Promise.all([
        fetchWorkspaceMembers(getAccessToken),
        fetchWorkspaceInvitations(getAccessToken),
      ])
      setMembers(memberRows)
      setInvitations(inviteRows)
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Could not load workspace members and invitations.',
      )
    } finally {
      setIsLoading(false)
    }
  }, [canManageTeam, getAccessToken])

  useEffect(() => {
    if (!canManageTeam) return
    let active = true
    async function init() {
      try {
        const [memberRows, inviteRows] = await Promise.all([
          fetchWorkspaceMembers(getAccessToken),
          fetchWorkspaceInvitations(getAccessToken),
        ])
        if (!active) return
        setMembers(memberRows)
        setInvitations(inviteRows)
      } catch (err) {
        if (!active) return
        setError(
          err instanceof Error
            ? err.message
            : 'Could not load workspace members and invitations.',
        )
      } finally {
        if (active) setIsLoading(false)
      }
    }
    void init()
    return () => {
      active = false
    }
  }, [canManageTeam, getAccessToken])

  async function handleInviteSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault()
    if (!inviteEmail.trim()) return
    setBusyId('create-invite')
    setError(null)
    setNotice(null)
    try {
      const created = await createWorkspaceInvitation(
        { email: inviteEmail.trim(), role_code: inviteRole },
        getAccessToken,
      )
      setInvitations((prev) => [created, ...prev])
      setInviteEmail('')
      setNotice(
        `Invited ${created.email} as ${created.role_code}. Share the sign-in link below so they can sign in with Google and accept.`,
      )
      if (created.login_url) {
        setCopiedUrl(created.login_url)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create invitation.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleRevoke(invitationId: string): Promise<void> {
    setBusyId(invitationId)
    setError(null)
    try {
      await revokeWorkspaceInvitation(invitationId, getAccessToken)
      setInvitations((prev) =>
        prev.map((inv) => (inv.id === invitationId ? { ...inv, status: 'REVOKED' } : inv)),
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not revoke invitation.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleRoleChange(userId: string, nextRole: UserRole): Promise<void> {
    if (!isOwner) return
    setBusyId(userId)
    setError(null)
    setNotice(null)
    try {
      const updated = await updateWorkspaceMemberRole(userId, nextRole, getAccessToken)
      setMembers((prev) =>
        prev.map((member) => (member.user_id === userId ? updated : member)),
      )
      setNotice(`Updated ${updated.email} to role ${updated.role_code}.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update member role.')
    } finally {
      setBusyId(null)
    }
  }

  async function handleCopyLoginUrl(url: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(url)
      setNotice(`Copied sign-in URL (${url}) to clipboard.`)
    } catch {
      setNotice(`Share this sign-in URL with the invited member: ${url}`)
    }
  }

  if (!canManageTeam) return null

  return (
    <div className="space-y-6">
      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
          title="Team management error"
        />
      )}

      {notice && (
        <Card className="border-[#BCE6FF] bg-[var(--color-primary-soft)]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="m-0 text-sm font-medium text-[#006BB8]">{notice}</p>
            {copiedUrl && (
              <Button
                onClick={() => void handleCopyLoginUrl(copiedUrl)}
                variant="secondary"
              >
                Copy sign-in link
              </Button>
            )}
          </div>
        </Card>
      )}

      <Card>
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="m-0 text-base font-semibold text-[var(--text-primary)]">
              Invite Team Member
            </h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">
              Invite teammates by their Google email address. They will see an Accept Invitation
              prompt immediately after signing in.
            </p>
          </div>
          <Button onClick={() => void loadTeamData()} variant="secondary">
            Refresh team
          </Button>
        </div>

        <form
          className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_220px_auto] sm:items-end"
          onSubmit={(e) => void handleInviteSubmit(e)}
        >
          <Input
            disabled={busyId === 'create-invite'}
            id="invite-member-email"
            label="Google email address"
            onChange={(e) => setInviteEmail(e.currentTarget.value)}
            placeholder="teammate@company.com"
            required
            type="email"
            value={inviteEmail}
          />
          <Select
            disabled={busyId === 'create-invite'}
            id="invite-member-role"
            label="Assigned role"
            onChange={(e) =>
              setInviteRole(e.currentTarget.value as Exclude<UserRole, 'user'>)
            }
            value={inviteRole}
          >
            {invitableRoles.map((role) => (
              <option key={role} value={role}>
                {role}
              </option>
            ))}
          </Select>
          <Button disabled={busyId === 'create-invite'} type="submit" variant="primary">
            {busyId === 'create-invite' ? 'Inviting...' : 'Send invite'}
          </Button>
        </form>
      </Card>

      {isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-32" label="Loading workspace invitations" />
          <Skeleton className="h-32" label="Loading workspace members" />
        </div>
      ) : (
        <>
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="m-0 text-base font-semibold text-[var(--text-primary)]">
                  Workspace Invitations
                </h2>
                <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
                  Pending and historical email invitations for this workspace.
                </p>
              </div>
              <Badge tone="neutral">
                <span className="tabular-nums">
                  {invitations.filter((i) => i.status === 'PENDING').length} pending
                </span>
              </Badge>
            </div>

            {invitations.length === 0 ? (
              <EmptyState
                description="Invite a teammate above to grant them role-based access after Google sign-in."
                title="No invitations yet"
              />
            ) : (
              <Table caption="Workspace email invitations">
                <thead>
                  <tr>
                    <th scope="col">Email</th>
                    <th scope="col">Role</th>
                    <th scope="col">Status</th>
                    <th scope="col">Expires</th>
                    <th scope="col">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {invitations.map((inv) => {
                    const canRevoke =
                      inv.status === 'PENDING' && (isOwner || inv.role_code !== 'owner')
                    return (
                      <tr key={inv.id}>
                        <td className="font-[var(--font-mono)] text-xs text-[var(--text-primary)]">
                          {inv.email}
                        </td>
                        <td className="font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
                          {inv.role_code}
                        </td>
                        <td>
                          <Badge tone={INVITE_STATUS_TONE[inv.status]}>{inv.status}</Badge>
                        </td>
                        <td className="font-[var(--font-mono)] text-xs tabular-nums text-[var(--text-secondary)]">
                          {formatWibDateTime(inv.expires_at)}
                        </td>
                        <td>
                          <div className="flex flex-wrap gap-2">
                            {inv.status === 'PENDING' && inv.login_url && (
                              <Button
                                onClick={() => void handleCopyLoginUrl(inv.login_url!)}
                                variant="secondary"
                              >
                                Copy link
                              </Button>
                            )}
                            {canRevoke && (
                              <Button
                                disabled={busyId === inv.id}
                                onClick={() => void handleRevoke(inv.id)}
                                variant="quiet"
                              >
                                {busyId === inv.id ? 'Revoking...' : 'Revoke'}
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </Table>
            )}
          </Card>

          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="m-0 text-base font-semibold text-[var(--text-primary)]">
                  Workspace Members
                </h2>
                <p className="mt-0.5 text-sm text-[var(--text-secondary)]">
                  Active PERLICA users and their role assignments in `public.user_roles`.
                </p>
              </div>
              <Badge tone="neutral">
                <span className="tabular-nums">{members.length} members</span>
              </Badge>
            </div>

            {members.length === 0 ? (
              <EmptyState
                description="Workspace members will appear here once authenticated."
                title="No members loaded"
              />
            ) : (
              <Table caption="Workspace members and roles">
                <thead>
                  <tr>
                    <th scope="col">Name</th>
                    <th scope="col">Email</th>
                    <th scope="col">Role</th>
                    <th scope="col">Assigned</th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((member) => (
                    <tr key={member.user_id}>
                      <td className="text-sm font-medium text-[var(--text-primary)]">
                        {member.full_name}
                      </td>
                      <td className="font-[var(--font-mono)] text-xs text-[var(--text-secondary)]">
                        {member.email}
                      </td>
                      <td>
                        {isOwner ? (
                          <select
                            aria-label={`Role for ${member.email}`}
                            className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1.5 font-[var(--font-mono)] text-xs text-[var(--text-primary)]"
                            disabled={busyId === member.user_id}
                            onChange={(e) =>
                              void handleRoleChange(
                                member.user_id,
                                e.currentTarget.value as UserRole,
                              )
                            }
                            value={member.role_code}
                          >
                            {ALL_ASSIGNABLE_ROLES.map((r) => (
                              <option key={r} value={r}>
                                {r}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <Badge tone="info">
                            <span className="font-[var(--font-mono)]">{member.role_code}</span>
                          </Badge>
                        )}
                      </td>
                      <td className="font-[var(--font-mono)] text-xs tabular-nums text-[var(--text-secondary)]">
                        {formatWibDateTime(member.assigned_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </>
      )}
    </div>
  )
}
