export function hasPermission(user, permission) {
  if (!permission) return true
  const permissions = user?.permissions || []
  return permissions.includes(permission)
}

export function hasAnyPermission(user, permissions = []) {
  if (!permissions.length) return true
  return permissions.some(permission => hasPermission(user, permission))
}

export function hasRole(user, role) {
  if (!role) return true
  const roles = user?.roles || []
  return roles.includes(role)
}

export function hasAnyRole(user, roles = []) {
  if (!roles.length) return true
  return roles.some(role => hasRole(user, role))
}
