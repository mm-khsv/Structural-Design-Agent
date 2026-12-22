import { useCallback, useEffect, useState, type FormEvent } from 'react'

type Project = {
  id: string
  project_code: string
  name: string
  project_type_id: string
  description?: string | null
  project_status: string
  record_status: string
  start_date?: string | null
  expected_end_date?: string | null
}

type Party = {
  id: string
  party_type: string
  name: string
}

type Role = {
  id: string
  role_code: string
  is_primary: boolean
}

type Contact = {
  id: string
  full_name: string
  job_title?: string | null
  phone?: string | null
  email?: string | null
  is_primary: boolean
}

type Identifier = {
  id: string
  identifier_type: string
  identifier_value: string
  issuing_authority?: string | null
}

type Props = {
  project: Project
  onBack: () => void
  onUpdated: () => void
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(
      typeof body?.detail === 'string'
        ? body.detail
        : `خطای سرور (${response.status})`,
    )
  }

  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export default function ProjectDetails({ project, onBack, onUpdated }: Props) {
  const base = `/api/v1/projects/${project.id}`

  const [parties, setParties] = useState<Party[]>([])
  const [identifiers, setIdentifiers] = useState<Identifier[]>([])
  const [roles, setRoles] = useState<Record<string, Role[]>>({})
  const [contacts, setContacts] = useState<Record<string, Contact[]>>({})
  const [tab, setTab] = useState<'parties' | 'identifiers' | 'project'>('parties')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const [partyForm, setPartyForm] = useState({ party_type: 'ORGANIZATION', name: '' })
  const [roleForms, setRoleForms] = useState<Record<string, { role_code: string; is_primary: boolean }>>({})
  const [contactForms, setContactForms] = useState<Record<string, {
    full_name: string
    job_title: string
    phone: string
    email: string
    is_primary: boolean
  }>>({})
  const [identifierForm, setIdentifierForm] = useState({
    identifier_type: '',
    identifier_value: '',
    issuing_authority: '',
  })
  const [projectForm, setProjectForm] = useState({
    name: project.name,
    project_type_id: project.project_type_id,
    description: project.description ?? '',
    start_date: project.start_date ?? '',
    expected_end_date: project.expected_end_date ?? '',
    project_status: project.project_status ?? 'PLANNED',
  })

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [partyData, identifierData] = await Promise.all([
        request<Party[]>(`${base}/parties`),
        request<Identifier[]>(`${base}/identifiers`),
      ])

      setParties(partyData)
      setIdentifiers(identifierData)

      const roleResults: Record<string, Role[]> = {}
      const contactResults: Record<string, Contact[]> = {}

      await Promise.all(partyData.map(async (party) => {
        const [partyRoles, partyContacts] = await Promise.all([
          request<Role[]>(`${base}/parties/${party.id}/roles`),
          request<Contact[]>(`${base}/parties/${party.id}/contacts`),
        ])
        roleResults[party.id] = partyRoles
        contactResults[party.id] = partyContacts
      }))

      setRoles(roleResults)
      setContacts(contactResults)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'دریافت اطلاعات ناموفق بود.')
    } finally {
      setLoading(false)
    }
  }, [base])

  useEffect(() => {
    void loadData()
  }, [loadData])

  async function perform(action: () => Promise<unknown>, successText: string) {
    setSaving(true)
    setError('')
    setMessage('')
    try {
      await action()
      setMessage(successText)
      await loadData()
      onUpdated()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'عملیات انجام نشد.')
    } finally {
      setSaving(false)
    }
  }

  async function addParty(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await perform(
      () => request(`${base}/parties`, {
        method: 'POST',
        body: JSON.stringify(partyForm),
      }),
      'طرف پروژه ثبت شد.',
    )
    setPartyForm({ party_type: 'ORGANIZATION', name: '' })
  }

  async function updateParty(party: Party) {
    const name = window.prompt('نام شخص یا سازمان:', party.name)
    if (name === null || !name.trim()) return
    await perform(
      () => request(`${base}/parties/${party.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ name: name.trim() }),
      }),
      'اطلاعات طرف پروژه ویرایش شد.',
    )
  }

  async function addRole(event: FormEvent<HTMLFormElement>, partyId: string) {
    event.preventDefault()
    const form = roleForms[partyId]
    if (!form?.role_code.trim()) return

    await perform(
      () => request(`${base}/parties/${partyId}/roles`, {
        method: 'POST',
        body: JSON.stringify({
          role_code: form.role_code.trim().toUpperCase(),
          is_primary: form.is_primary,
        }),
      }),
      'نقش به طرف پروژه اضافه شد.',
    )
    setRoleForms((current) => ({
      ...current,
      [partyId]: { role_code: '', is_primary: false },
    }))
  }

  async function deleteRole(partyId: string, roleId: string) {
    if (!window.confirm('این نقش حذف شود؟')) return
    await perform(
      () => request(`${base}/parties/${partyId}/roles/${roleId}`, { method: 'DELETE' }),
      'نقش حذف شد.',
    )
  }

  async function addContact(event: FormEvent<HTMLFormElement>, partyId: string) {
    event.preventDefault()
    const form = contactForms[partyId]
    if (!form?.full_name.trim()) return

    await perform(
      () => request(`${base}/parties/${partyId}/contacts`, {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          job_title: form.job_title || null,
          phone: form.phone || null,
          email: form.email || null,
        }),
      }),
      'مخاطب ثبت شد.',
    )
    setContactForms((current) => ({
      ...current,
      [partyId]: {
        full_name: '',
        job_title: '',
        phone: '',
        email: '',
        is_primary: false,
      },
    }))
  }

  async function editContact(partyId: string, contact: Contact) {
    const full_name = window.prompt('نام مخاطب:', contact.full_name)
    if (full_name === null || !full_name.trim()) return
    const phone = window.prompt('شماره تماس:', contact.phone ?? '')
    if (phone === null) return

    await perform(
      () => request(`${base}/parties/${partyId}/contacts/${contact.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ full_name: full_name.trim(), phone: phone || null }),
      }),
      'مخاطب ویرایش شد.',
    )
  }

  async function deleteContact(partyId: string, contactId: string) {
    if (!window.confirm('این مخاطب حذف شود؟')) return
    await perform(
      () => request(`${base}/parties/${partyId}/contacts/${contactId}`, {
        method: 'DELETE',
      }),
      'مخاطب حذف شد.',
    )
  }

  async function addIdentifier(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await perform(
      () => request(`${base}/identifiers`, {
        method: 'POST',
        body: JSON.stringify({
          ...identifierForm,
          issuing_authority: identifierForm.issuing_authority || null,
        }),
      }),
      'شناسه خارجی ثبت شد.',
    )
    setIdentifierForm({
      identifier_type: '',
      identifier_value: '',
      issuing_authority: '',
    })
  }

  async function deleteIdentifier(id: string) {
    if (!window.confirm('این شناسه خارجی حذف شود؟')) return
    await perform(
      () => request(`${base}/identifiers/${id}`, { method: 'DELETE' }),
      'شناسه خارجی حذف شد.',
    )
  }

  async function updateProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await perform(
      () => request(`/api/v1/projects/${project.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: projectForm.name,
          project_type_id: projectForm.project_type_id,
          description: projectForm.description || null,
          start_date: projectForm.start_date || null,
          expected_end_date: projectForm.expected_end_date || null,
          project_status: projectForm.project_status,
        }),
      }),
      'اطلاعات پروژه به‌روزرسانی شد.',
    )
  }

  const fieldStyle = {
    width: '100%',
    padding: '10px 12px',
    border: '1px solid var(--border-color, #ddd)',
    borderRadius: '8px',
    background: 'var(--input-bg, white)',
    color: 'inherit',
    font: 'inherit',
    boxSizing: 'border-box' as const,
  }

  const cardStyle = {
    border: '1px solid var(--border-color, #e5e7eb)',
    borderRadius: '12px',
    padding: '16px',
    marginBottom: '14px',
  }

  const buttonStyle = {
    border: '1px solid var(--border-color, #ddd)',
    borderRadius: '8px',
    padding: '8px 12px',
    cursor: 'pointer',
    background: 'var(--button-bg, #f8fafc)',
    color: 'inherit',
    font: 'inherit',
  }

  return (
    <section dir="rtl" style={{ width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', marginBottom: 20 }}>
        <div>
          <button type="button" style={buttonStyle} onClick={onBack}>← بازگشت به پروژه‌ها</button>
          <h1 style={{ marginBottom: 4 }}>{project.name}</h1>
          <span style={{ color: 'var(--muted, #777)' }}>{project.project_code}</span>
        </div>
        <button
          type="button"
          style={{ ...buttonStyle, width: 'auto', minWidth: 0, flex: '0 0 auto', alignSelf: 'flex-start', whiteSpace: 'nowrap' }}
          onClick={() => void loadData()}
          disabled={loading}
        >
          ↻ به‌روزرسانی
        </button>
      </div>

      {message && <div role="status" style={{ ...cardStyle, color: 'green' }}>{message}</div>}
      {error && <div role="alert" style={{ ...cardStyle, color: '#b91c1c' }}>{error}</div>}

      <nav style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 18 }}>
        <button style={buttonStyle} onClick={() => setTab('parties')}>اشخاص و سازمان‌ها</button>
        <button style={buttonStyle} onClick={() => setTab('identifiers')}>شناسه‌های خارجی</button>
        <button style={buttonStyle} onClick={() => setTab('project')}>اطلاعات پایه</button>
      </nav>

      {loading ? <p>در حال دریافت اطلاعات...</p> : null}

      {tab === 'project' && (
        <form onSubmit={updateProject} style={cardStyle}>
          <h2>ویرایش اطلاعات پروژه</h2>
          <label style={{ display: 'block', marginBottom: 12 }}>
            عنوان پروژه
            <input required maxLength={200} style={fieldStyle} value={projectForm.name}
              onChange={(e) => setProjectForm({ ...projectForm, name: e.target.value })} />
          </label>
          <label style={{ display: 'block', marginBottom: 12 }}>
            شرح پروژه
            <textarea rows={3} style={fieldStyle} value={projectForm.description}
              onChange={(e) => setProjectForm({ ...projectForm, description: e.target.value })} />
          </label>
          <label style={{ display: 'block', marginBottom: 12 }}>
            وضعیت پروژه
            <select
              style={fieldStyle}
              value={projectForm.project_status}
              onChange={(e) => setProjectForm({ ...projectForm, project_status: e.target.value })}
            >
              <option value="PLANNED">برنامه‌ریزی‌شده</option>
              <option value="ACTIVE">در حال اجرا</option>
              <option value="ON_HOLD">متوقف‌شده</option>
              <option value="COMPLETED">تکمیل‌شده</option>
              <option value="CANCELLED">لغوشده</option>
            </select>
          </label>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
            <label style={{ flex: 1, minWidth: 180 }}>
              تاریخ شروع
              <input type="date" style={fieldStyle} value={projectForm.start_date}
                onChange={(e) => setProjectForm({ ...projectForm, start_date: e.target.value })} />
            </label>
            <label style={{ flex: 1, minWidth: 180 }}>
              پایان پیش‌بینی‌شده
              <input type="date" min={projectForm.start_date || undefined} style={fieldStyle}
                value={projectForm.expected_end_date}
                onChange={(e) => setProjectForm({ ...projectForm, expected_end_date: e.target.value })} />
            </label>
          </div>
          <button disabled={saving} type="submit" className="primary-button" style={{ marginTop: 16 }}>
            {saving ? 'در حال ذخیره...' : 'ذخیره تغییرات'}
          </button>
        </form>
      )}

      {tab === 'parties' && (
        <>
          <form onSubmit={addParty} style={cardStyle}>
            <h2>افزودن شخص یا سازمان</h2>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <select style={{ ...fieldStyle, flex: '0 0 180px' }} value={partyForm.party_type}
                onChange={(e) => setPartyForm({ ...partyForm, party_type: e.target.value })}>
                <option value="ORGANIZATION">سازمان</option>
                <option value="PERSON">شخص</option>
              </select>
              <input required maxLength={200} style={{ ...fieldStyle, flex: 1, minWidth: 180 }}
                placeholder="نام شخص یا سازمان" value={partyForm.name}
                onChange={(e) => setPartyForm({ ...partyForm, name: e.target.value })} />
              <button disabled={saving} className="primary-button" type="submit">＋ افزودن</button>
            </div>
          </form>

          {parties.map((party) => (
            <article key={party.id} style={cardStyle}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}>
                <div>
                  <h3 style={{ margin: 0 }}>{party.name}</h3>
                  <small>{party.party_type === 'PERSON' ? 'شخص' : 'سازمان'}</small>
                </div>
                <button style={buttonStyle} onClick={() => void updateParty(party)}>ویرایش نام</button>
              </div>

              <h4>نقش‌ها</h4>
              {(roles[party.id] ?? []).map((role) => (
                <div key={role.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0' }}>
                  <span>{role.role_code} {role.is_primary ? '★ اصلی' : ''}</span>
                  <button style={buttonStyle} onClick={() => void deleteRole(party.id, role.id)}>حذف</button>
                </div>
              ))}
              <form onSubmit={(e) => void addRole(e, party.id)} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
                <input required style={{ ...fieldStyle, flex: 1, minWidth: 140 }}
                  placeholder="کد نقش، مانند CLIENT"
                  value={roleForms[party.id]?.role_code ?? ''}
                  onChange={(e) => setRoleForms((v) => ({ ...v, [party.id]: { role_code: e.target.value, is_primary: v[party.id]?.is_primary ?? false } }))} />
                <label style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <input type="checkbox" checked={roleForms[party.id]?.is_primary ?? false}
                    onChange={(e) => setRoleForms((v) => ({ ...v, [party.id]: { role_code: v[party.id]?.role_code ?? '', is_primary: e.target.checked } }))} />
                  نقش اصلی
                </label>
                <button type="submit" style={buttonStyle} disabled={saving}>افزودن نقش</button>
              </form>

              <h4>مخاطبین</h4>
              {(contacts[party.id] ?? []).map((contact) => (
                <div key={contact.id} style={{ borderTop: '1px solid var(--border-color, #eee)', padding: '9px 0' }}>
                  <strong>{contact.full_name}</strong> {contact.is_primary ? '★ مخاطب اصلی' : ''}
                  <div style={{ color: 'var(--muted, #777)', fontSize: 13 }}>
                    {[contact.job_title, contact.phone, contact.email].filter(Boolean).join(' · ') || 'اطلاعات تکمیلی ثبت نشده'}
                  </div>
                  <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
                    <button style={buttonStyle} onClick={() => void editContact(party.id, contact)}>ویرایش</button>
                    <button style={buttonStyle} onClick={() => void deleteContact(party.id, contact.id)}>حذف</button>
                  </div>
                </div>
              ))}
              <form onSubmit={(e) => void addContact(e, party.id)} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(150px,1fr))', gap: 8, marginTop: 10 }}>
                <input required style={fieldStyle} placeholder="نام مخاطب"
                  value={contactForms[party.id]?.full_name ?? ''}
                  onChange={(e) => setContactForms((v) => ({ ...v, [party.id]: { ...v[party.id], full_name: e.target.value } }))} />
                <input style={fieldStyle} placeholder="سمت"
                  value={contactForms[party.id]?.job_title ?? ''}
                  onChange={(e) => setContactForms((v) => ({ ...v, [party.id]: { ...v[party.id], job_title: e.target.value } }))} />
                <input style={fieldStyle} placeholder="تلفن"
                  value={contactForms[party.id]?.phone ?? ''}
                  onChange={(e) => setContactForms((v) => ({ ...v, [party.id]: { ...v[party.id], phone: e.target.value } }))} />
                <input type="email" style={fieldStyle} placeholder="ایمیل"
                  value={contactForms[party.id]?.email ?? ''}
                  onChange={(e) => setContactForms((v) => ({ ...v, [party.id]: { ...v[party.id], email: e.target.value } }))} />
                <label style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                  <input type="checkbox" checked={contactForms[party.id]?.is_primary ?? false}
                    onChange={(e) => setContactForms((v) => ({ ...v, [party.id]: { ...v[party.id], is_primary: e.target.checked } }))} />
                  مخاطب اصلی
                </label>
                <button type="submit" style={buttonStyle} disabled={saving}>افزودن مخاطب</button>
              </form>
            </article>
          ))}
          {!loading && parties.length === 0 && <p>هنوز شخص یا سازمانی برای این پروژه ثبت نشده است.</p>}
        </>
      )}

      {tab === 'identifiers' && (
        <>
          <form onSubmit={addIdentifier} style={cardStyle}>
            <h2>ثبت شناسه خارجی</h2>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(160px,1fr))', gap: 10 }}>
              <input required maxLength={50} style={fieldStyle} placeholder="نوع شناسه"
                value={identifierForm.identifier_type}
                onChange={(e) => setIdentifierForm({ ...identifierForm, identifier_type: e.target.value })} />
              <input required maxLength={150} style={fieldStyle} placeholder="مقدار شناسه"
                value={identifierForm.identifier_value}
                onChange={(e) => setIdentifierForm({ ...identifierForm, identifier_value: e.target.value })} />
              <input maxLength={150} style={fieldStyle} placeholder="مرجع صادرکننده"
                value={identifierForm.issuing_authority}
                onChange={(e) => setIdentifierForm({ ...identifierForm, issuing_authority: e.target.value })} />
              <button type="submit" className="primary-button" disabled={saving}>ثبت شناسه</button>
            </div>
          </form>

          {identifiers.map((item) => (
            <div key={item.id} style={{ ...cardStyle, display: 'flex', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}>
              <div>
                <strong>{item.identifier_type}: </strong>{item.identifier_value}
                <div style={{ color: 'var(--muted, #777)', fontSize: 13 }}>{item.issuing_authority || 'مرجع صادرکننده مشخص نشده'}</div>
              </div>
              <button style={buttonStyle} onClick={() => void deleteIdentifier(item.id)}>حذف</button>
            </div>
          ))}
          {!loading && identifiers.length === 0 && <p>شناسه خارجی ثبت نشده است.</p>}
        </>
      )}
    </section>
  )
}
