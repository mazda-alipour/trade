type AvatarUser = {
  name?: string | null;
  email?: string | null;
  phone?: string | null;
  avatar?: string | null;
};

export function UserAvatar({ user, size = 28 }: { user: AvatarUser; size?: number }) {
  const label = user.name || user.email || user.phone || "?";
  if (user.avatar) {
    return (
      <img
        className="sg-avatar"
        src={user.avatar}
        alt={label}
        width={size}
        height={size}
        style={{ width: size, height: size }}
        referrerPolicy="no-referrer"
      />
    );
  }
  return (
    <span className="sg-avatar sg-avatar--fallback" style={{ width: size, height: size }} aria-hidden="true">
      {label.trim().slice(0, 1).toUpperCase()}
    </span>
  );
}
