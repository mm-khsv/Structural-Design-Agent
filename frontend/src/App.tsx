import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import './App.css'
import ProjectDetails from './ProjectDetails'

type ProjectType = {
  id: string
  code: string
  name: string
  description?: string | null
  is_active: boolean
}

type Project = {
  id: string
  project_code: string
  project_type_id: string
  project_type?: { name?: string } | string | null
  project_type_name?: string
  name: string
  description?: string | null
  project_status: string
  record_status: string
  start_date?: string | null
  expected_end_date?: string | null
  actual_end_date?: string | null
}

type ModalType = 'project' | 'type' | null

const statusLabels: Record<string, string> = {
  PLANNED: 'برنامه‌ریزی‌شده',
  ACTIVE: 'در حال اجرا',
  ON_HOLD: 'متوقف‌شده',
  COMPLETED: 'تکمیل‌شده',
  CANCELLED: 'لغوشده',
}



function toPersianDate(value?: string | null) {
  if (!value) return '—'

  const [year, month, day] = value.slice(0, 10).split('-').map(Number)
  if (!year || !month || !day) return '—'

  return new Date(year, month - 1, day).toLocaleDateString('fa-IR', {
    calendar: 'persian',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  })
}
async function apiRequest<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })

  if (!response.ok) {
    let message = `خطای سرور (${response.status})`
    try {
      const body = await response.json()
      message = body.detail
        ? typeof body.detail === 'string'
          ? body.detail
          : JSON.stringify(body.detail)
        : message
    } catch {
      // Keep the HTTP error message.
    }
    throw new Error(message)
  }

  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [selectedProject, setSelectedProject] = useState<Project | null>(null)
  const [projectTypes, setProjectTypes] = useState<ProjectType[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [search, setSearch] = useState('')
  const [activeNav, setActiveNav] = useState('projects')
  const [modal, setModal] = useState<ModalType>(null)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  const [projectForm, setProjectForm] = useState({
    name: '',
    project_type_id: '',
    description: '',
    start_date: '',
    expected_end_date: '',
  })

  const [typeForm, setTypeForm] = useState({
    code: '',
    name: '',
    description: '',
  })

  const [editingTypeId, setEditingTypeId] = useState<string | null>(null)
  const [editingTypeForm, setEditingTypeForm] = useState({
    name: '',
    description: '',
    is_active: true,
  })

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [projectData, typeData] = await Promise.all([
        apiRequest<Project[] | { items: Project[] }>('/api/v1/projects?skip=0&limit=50'),
        apiRequest<ProjectType[] | { items: ProjectType[] }>('/api/v1/project-types'),
      ])

      setProjects(Array.isArray(projectData) ? projectData : projectData.items ?? [])
      setProjectTypes(Array.isArray(typeData) ? typeData : typeData.items ?? [])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ارتباط با سرور برقرار نشد.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const filteredProjects = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return projects
    return projects.filter((project) =>
      [
        project.name,
        project.project_code,
        statusLabels[project.project_status] ?? project.project_status,
      ].some((value) => value?.toLowerCase().includes(query)),
    )
  }, [projects, search])

  const activeCount = projects.filter((p) => p.project_status === 'ACTIVE').length
  const completedCount = projects.filter((p) => p.project_status === 'COMPLETED').length
  const activeTypes = projectTypes.filter((type) => type.is_active)
  const projectTypeNames = useMemo(
    () => new Map(projectTypes.map((type) => [type.id, type.name])),
    [projectTypes],
  )

  function openModal(type: Exclude<ModalType, null>) {
    setFormError('')
    setSuccess('')
    setModal(type)
  }

  function closeModal() {
    if (saving) return
    setModal(null)
    setFormError('')
  }

  async function submitProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setFormError('')

    try {
      const payload = {
        name: projectForm.name.trim(),
        project_type_id: projectForm.project_type_id,
        description: projectForm.description.trim() || null,
        start_date: projectForm.start_date || null,
        expected_end_date: projectForm.expected_end_date || null,
      }

      await apiRequest<Project>('/api/v1/projects', {
        method: 'POST',
        body: JSON.stringify(payload),
      })

      setModal(null)
      setProjectForm({
        name: '',
        project_type_id: '',
        description: '',
        start_date: '',
        expected_end_date: '',
      })
      setSuccess('پروژه با موفقیت ثبت شد.')
      await loadData()
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'ثبت پروژه انجام نشد.')
    } finally {
      setSaving(false)
    }
  }

  async function submitType(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setFormError('')

    try {
      const created = await apiRequest<ProjectType>('/api/v1/project-types', {
        method: 'POST',
        body: JSON.stringify({
          code: typeForm.code.trim().toUpperCase(),
          name: typeForm.name.trim(),
          description: typeForm.description.trim() || null,
        }),
      })

      setProjectTypes((current) => [...current, created])
      setProjectForm((current) => ({ ...current, project_type_id: created.id }))
      setTypeForm({ code: '', name: '', description: '' })
      setModal(null)
      setSuccess('نوع پروژه با موفقیت ثبت شد. اکنون می‌توانی پروژه را ایجاد کنی.')
      await loadData()
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'ثبت نوع پروژه انجام نشد.')
    } finally {
      setSaving(false)
    }
  }

  async function saveProjectType(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!editingTypeId) return

    setSaving(true)
    setError('')
    setSuccess('')

    try {
      await apiRequest<ProjectType>(`/api/v1/project-types/${editingTypeId}`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: editingTypeForm.name.trim(),
          description: editingTypeForm.description.trim() || null,
          is_active: editingTypeForm.is_active,
        }),
      })

      setEditingTypeId(null)
      setSuccess('اطلاعات نوع پروژه با موفقیت به‌روزرسانی شد.')
      await loadData()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'ویرایش نوع پروژه انجام نشد.')
    } finally {
      setSaving(false)
    }
  }

  function startEditingType(type: ProjectType) {
    setEditingTypeId(type.id)
    setEditingTypeForm({
      name: type.name,
      description: type.description ?? '',
      is_active: type.is_active,
    })
    setError('')
    setSuccess('')
  }

  return (
    <div className="app-shell" dir="rtl">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">ف</div>
          <div>
            <div className="brand-name">فرازنام</div>
            <div className="brand-caption">دستیار طراحی سازه</div>
          </div>
        </div>

        <div className="sidebar-section-label">فضای کاری</div>
        <nav className="main-nav">
          <button
            type="button"
            className={`nav-item ${activeNav === 'projects' ? 'selected' : ''}`}
            onClick={() => setActiveNav('projects')}
          >
            <span className="nav-icon">▦</span>
            <span>پروژه‌ها</span>
            <span className="nav-count">{projects.length}</span>
          </button>
          <button
            type="button"
            className={`nav-item ${activeNav === 'types' ? 'selected' : ''}`}
            onClick={() => {
              setActiveNav('types')
              setSuccess('')
              setEditingTypeId(null)
              void loadData()
            }}
          >
            <span className="nav-icon">⌘</span>
            <span>انواع پروژه</span>
            <span className="nav-count">{projectTypes.length}</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-divider" />
          <div className="user-profile">
            <div className="avatar">م</div>
            <div className="user-info">
              <strong>مدیر فضای کاری</strong>
              <span>حساب کاربری</span>
            </div>
            <span className="profile-menu">···</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <span>فضای کاری</span>
            <span className="breadcrumb-separator">/</span>
            {selectedProject ? (
              <>
                <button type="button" className="breadcrumb-back" onClick={() => setSelectedProject(null)}>
                  پروژه‌ها
                </button>
                <span className="breadcrumb-separator">/</span>
                <strong>{selectedProject.name}</strong>
              </>
            ) : (
              <strong>پروژه‌ها</strong>
            )}
          </div>
          <div className="topbar-actions">
            <span className="environment"><span /> محیط توسعه</span>
            <div className="topbar-avatar">م</div>
          </div>
        </header>

        <div className="page-content">
          {selectedProject ? (
            <ProjectDetails
              project={selectedProject}
              onBack={() => setSelectedProject(null)}
              onUpdated={() => void loadData()}
            />
          ) : (
          <>
          <section className="page-heading">
            <div>
              <div className="eyebrow">مدیریت اطلاعات پروژه</div>
              <h1>{activeNav === 'types' ? 'انواع پروژه' : 'پروژه‌ها'}</h1>
              <p>{activeNav === 'types' ? 'انواع پروژه را مشاهده و وضعیت و اطلاعات آن‌ها را مدیریت کنید.' : 'پروژه‌های مجموعه را مشاهده و اطلاعات پایه آن‌ها را مدیریت کنید.'}</p>
            </div>
            <div className="heading-actions">
              <button
                type="button"
                className="refresh-button"
                onClick={() => void loadData()}
                disabled={loading}
              >
                <span className={loading ? 'refresh-icon spinning' : 'refresh-icon'}>↻</span>
                به‌روزرسانی
              </button>
              <button type="button" className="primary-button" onClick={() => openModal(activeNav === 'types' ? 'type' : 'project')}>
                <span>＋</span>
                {activeNav === 'types' ? 'نوع پروژه جدید' : 'پروژه جدید'}
              </button>
            </div>
          </section>

          {success && (
            <div className="notice success-notice">
              <span>✓</span>
              <span>{success}</span>
              <button type="button" onClick={() => setSuccess('')} aria-label="بستن">×</button>
            </div>
          )}

          {activeNav === 'types' ? (
            <section className="projects-panel types-panel">
              <div className="panel-heading">
                <div>
                  <h2>فهرست انواع پروژه</h2>
                  <p>مدیریت طبقه‌بندی پروژه‌های مجموعه</p>
                </div>
                <span className="nav-count">{projectTypes.length} نوع</span>
              </div>

              {success && (
                <div className="notice success-notice">
                  <span>✓</span>
                  <span>{success}</span>
                </div>
              )}

              {error ? (
                <div className="state-message error-state">
                  <strong>دریافت یا ذخیره اطلاعات ناموفق بود</strong>
                  <span>{error}</span>
                  <button type="button" className="retry-button" onClick={() => void loadData()}>
                    تلاش مجدد
                  </button>
                </div>
              ) : loading ? (
                <div className="state-message">
                  <div className="loader" />
                  <span>در حال دریافت انواع پروژه...</span>
                </div>
              ) : projectTypes.length === 0 ? (
                <div className="empty-state">
                  <h3>هنوز نوع پروژه‌ای ثبت نشده است</h3>
                  <p>برای شروع، یک نوع پروژه ایجاد کنید.</p>
                  <button type="button" className="primary-button" onClick={() => openModal('type')}>
                    ＋ ثبت نوع پروژه
                  </button>
                </div>
              ) : (
                <div className="table-wrapper">
                  <table>
                    <thead>
                      <tr>
                        <th>کد</th>
                        <th>عنوان</th>
                        <th>توضیحات</th>
                        <th>وضعیت</th>
                        <th>عملیات</th>
                      </tr>
                    </thead>
                    <tbody>
                      {projectTypes.map((type) => (
                        <tr key={type.id}>
                          <td><span className="project-code">{type.code}</span></td>
                          {editingTypeId === type.id ? (
                            <>
                              <td>
                                <input
                                  className="type-edit-input"
                                  required
                                  maxLength={150}
                                  value={editingTypeForm.name}
                                  onChange={(event) => setEditingTypeForm(current => ({
                                    ...current,
                                    name: event.target.value,
                                  }))}
                                />
                              </td>
                              <td>
                                <input
                                  className="type-edit-input"
                                  value={editingTypeForm.description}
                                  onChange={(event) => setEditingTypeForm(current => ({
                                    ...current,
                                    description: event.target.value,
                                  }))}
                                  placeholder="توضیحات اختیاری"
                                />
                              </td>
                              <td>
                                <label className="type-active-toggle">
                                  <input
                                    type="checkbox"
                                    checked={editingTypeForm.is_active}
                                    onChange={(event) => setEditingTypeForm(current => ({
                                      ...current,
                                      is_active: event.target.checked,
                                    }))}
                                  />
                                  فعال
                                </label>
                              </td>
                              <td>
                                <div className="type-actions">
                                  <button
                                    type="button"
                                    className="type-save-button"
                                    disabled={saving || !editingTypeForm.name.trim()}
                                    onClick={() => {
                                      const form = document.getElementById(`type-form-${type.id}`) as HTMLFormElement | null
                                      form?.requestSubmit()
                                    }}
                                  >
                                    ذخیره
                                  </button>
                                  <button
                                    type="button"
                                    className="type-cancel-button"
                                    disabled={saving}
                                    onClick={() => setEditingTypeId(null)}
                                  >
                                    انصراف
                                  </button>
                                </div>
                                <form
                                  id={`type-form-${type.id}`}
                                  onSubmit={saveProjectType}
                                  className="type-hidden-form"
                                />
                              </td>
                            </>
                          ) : (
                            <>
                              <td>{type.name}</td>
                              <td>{type.description || '—'}</td>
                              <td>
                                <span className={`status-badge ${type.is_active ? 'active' : 'cancelled'}`}>
                                  {type.is_active ? 'فعال' : 'غیرفعال'}
                                </span>
                              </td>
                              <td>
                                <button
                                  type="button"
                                  className="type-edit-button"
                                  onClick={() => startEditingType(type)}
                                >
                                  ویرایش
                                </button>
                              </td>
                            </>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : (
          <>
          <section className="stats-grid">
            <div className="stat-card">
              <div className="stat-top">
                <span>کل پروژه‌ها</span>
                <span className="stat-icon purple">▦</span>
              </div>
              <div className="stat-value">{loading ? '—' : projects.length}</div>
              <div className="stat-description">پروژه‌های ثبت‌شده در سامانه</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">
                <span>پروژه‌های فعال</span>
                <span className="stat-icon green">↗</span>
              </div>
              <div className="stat-value">{loading ? '—' : activeCount}</div>
              <div className="stat-description">در حال اجرا</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">
                <span>پروژه‌های تکمیل‌شده</span>
                <span className="stat-icon blue">✓</span>
              </div>
              <div className="stat-value">{loading ? '—' : completedCount}</div>
              <div className="stat-description">به پایان رسیده</div>
            </div>
          </section>

          <section className="projects-panel">
            <div className="panel-heading">
              <div>
                <h2>فهرست پروژه‌ها</h2>
                <p>اطلاعات پایه و وضعیت پروژه‌های ثبت‌شده</p>
              </div>
              <div className="project-tools">
                <div className="search-box">
                  <span>⌕</span>
                  <input
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="جست‌وجوی نام یا کد پروژه..."
                  />
                </div>
              </div>
            </div>

            {loading ? (
              <div className="state-message">
                <div className="loader" />
                <span>در حال دریافت اطلاعات پروژه‌ها...</span>
              </div>
            ) : error ? (
              <div className="state-message error-state">
                <div className="state-symbol">!</div>
                <strong>دریافت اطلاعات ناموفق بود</strong>
                <span>{error}</span>
                <button type="button" className="retry-button" onClick={() => void loadData()}>
                  تلاش مجدد
                </button>
              </div>
            ) : filteredProjects.length === 0 ? (
              <div className="empty-state">
                <div className="empty-illustration">
                  <div className="empty-document"><span /><span /><span /></div>
                  <div className="empty-plus">+</div>
                </div>
                <h3>{search ? 'پروژه‌ای پیدا نشد' : 'هنوز پروژه‌ای ثبت نشده است'}</h3>
                <p>
                  {search
                    ? 'عبارت جست‌وجو را تغییر دهید و دوباره تلاش کنید.'
                    : 'برای شروع، اولین پروژه مجموعه را ثبت کنید.'}
                </p>
                {!search && (
                  <button type="button" className="primary-button empty-action" onClick={() => openModal(activeNav === 'types' ? 'type' : 'project')}>
                    ＋ ثبت اولین پروژه
                  </button>
                )}
                {search && (
                  <button type="button" className="clear-search" onClick={() => setSearch('')}>
                    پاک‌کردن جست‌وجو
                  </button>
                )}
              </div>
            ) : (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>کد پروژه</th>
                      <th>عنوان پروژه</th>
                      <th>نوع پروژه</th>
                      <th>وضعیت</th>
                      <th>تاریخ شروع</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredProjects.map((project) => (
                      <tr key={project.id}>
                        <td><span className="project-code">{project.project_code}</span></td>
                        <td className="project-name">
                          <button
                            type="button"
                            className="project-detail-link"
                            onClick={() => setSelectedProject(project)}
                          >
                            {project.name}
                          </button>
                        </td>
                        <td>
                          {projectTypeNames.get(project.project_type_id) ??
                            (typeof project.project_type === 'object'
                              ? project.project_type?.name
                              : project.project_type ?? project.project_type_name) ??
                            '—'}
                        </td>
                        <td>
                          <span className={`status-badge ${project.project_status?.toLowerCase()}`}>
                            {statusLabels[project.project_status] ?? project.project_status}
                          </span>
                        </td>
                        <td>{toPersianDate(project.start_date)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {!loading && !error && projects.length > 0 && (
              <div className="panel-footer">
                <span>نمایش {filteredProjects.length} از {projects.length} پروژه</span>
              </div>
            )}
          </section>

          <footer className="page-footer">
            <span>فرازنام</span>
            <span>سامانه مدیریت اطلاعات پروژه‌های طراحی سازه</span>
          </footer>
          </>
          )}
          </>
          )}
        </div>
      </main>

      {modal && (
        <div className="modal-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) closeModal()
        }}>
          <section className="modal-card" role="dialog" aria-modal="true">
            <div className="modal-header">
              <div>
                <div className="eyebrow">{modal === 'project' ? 'مدیریت پروژه' : 'اطلاعات پایه'}</div>
                <h2>{modal === 'project' ? 'ایجاد پروژه جدید' : 'ثبت نوع پروژه'}</h2>
                <p>
                  {modal === 'project'
                    ? 'اطلاعات اولیه پروژه را وارد کنید.'
                    : 'نوع پروژه را مطابق طبقه‌بندی مورد تأیید مجموعه تعریف کنید.'}
                </p>
              </div>
              <button type="button" className="modal-close" onClick={closeModal} disabled={saving}>×</button>
            </div>

            {modal === 'project' ? (
              <form className="modal-form" onSubmit={submitProject}>
                <label>
                  عنوان پروژه <span>*</span>
                  <input
                    required
                    maxLength={200}
                    value={projectForm.name}
                    onChange={(event) => setProjectForm({ ...projectForm, name: event.target.value })}
                    placeholder="مثلاً طراحی ساختمان اداری"
                  />
                </label>

                <label>
                  نوع پروژه <span>*</span>
                  <select
                    required
                    value={projectForm.project_type_id}
                    onChange={(event) => setProjectForm({ ...projectForm, project_type_id: event.target.value })}
                  >
                    <option value="">انتخاب نوع پروژه</option>
                    {activeTypes.map((type) => (
                      <option key={type.id} value={type.id}>{type.name} ({type.code})</option>
                    ))}
                  </select>
                </label>

                {activeTypes.length === 0 && (
                  <div className="inline-hint">
                    هنوز نوع پروژه فعالی ثبت نشده است.
                    <button type="button" onClick={() => openModal('type')}>ثبت نوع پروژه</button>
                  </div>
                )}

                <label>
                  شرح پروژه
                  <textarea
                    rows={3}
                    value={projectForm.description}
                    onChange={(event) => setProjectForm({ ...projectForm, description: event.target.value })}
                    placeholder="توضیحات تکمیلی (اختیاری)"
                  />
                </label>

                <div className="form-grid">
                  <label>
                    تاریخ شروع
                    <input
                      type="date"
                      value={projectForm.start_date}
                      onChange={(event) => setProjectForm({ ...projectForm, start_date: event.target.value })}
                    />
                  </label>
                  <label>
                    تاریخ پایان پیش‌بینی‌شده
                    <input
                      type="date"
                      min={projectForm.start_date || undefined}
                      value={projectForm.expected_end_date}
                      onChange={(event) => setProjectForm({ ...projectForm, expected_end_date: event.target.value })}
                    />
                  </label>
                </div>

                {formError && <div className="form-error">{formError}</div>}

                <div className="modal-actions">
                  <button type="button" className="secondary-button" onClick={closeModal} disabled={saving}>انصراف</button>
                  <button
                    type="submit"
                    className="primary-button"
                    disabled={saving || activeTypes.length === 0}
                  >
                    {saving ? 'در حال ثبت...' : 'ثبت پروژه'}
                  </button>
                </div>
              </form>
            ) : (
              <form className="modal-form" onSubmit={submitType}>
                <label>
                  کد نوع پروژه <span>*</span>
                  <input
                    required
                    maxLength={50}
                    value={typeForm.code}
                    onChange={(event) => setTypeForm({ ...typeForm, code: event.target.value.toUpperCase() })}
                    placeholder="کد مورد تأیید مجموعه"
                  />
                </label>
                <label>
                  عنوان نوع پروژه <span>*</span>
                  <input
                    required
                    maxLength={100}
                    value={typeForm.name}
                    onChange={(event) => setTypeForm({ ...typeForm, name: event.target.value })}
                    placeholder="عنوان نوع پروژه"
                  />
                </label>
                <label>
                  توضیحات
                  <textarea
                    rows={3}
                    value={typeForm.description}
                    onChange={(event) => setTypeForm({ ...typeForm, description: event.target.value })}
                    placeholder="توضیحات (اختیاری)"
                  />
                </label>

                {formError && <div className="form-error">{formError}</div>}

                <div className="modal-actions">
                  <button type="button" className="secondary-button" onClick={closeModal} disabled={saving}>انصراف</button>
                  <button type="submit" className="primary-button" disabled={saving}>
                    {saving ? 'در حال ثبت...' : 'ثبت نوع پروژه'}
                  </button>
                </div>
              </form>
            )}
          </section>
        </div>
      )}
    </div>
  )
}

export default App
