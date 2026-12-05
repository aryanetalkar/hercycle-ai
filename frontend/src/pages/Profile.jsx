import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  changePasswordRequest,
  deleteAccountRequest,
  updateProfileRequest,
} from "../api/users";
import { Button, Card, Input, Modal, Toast } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function Profile() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState(user?.name || "");
  const [profileMsg, setProfileMsg] = useState(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [passwords, setPasswords] = useState({
    current_password: "",
    new_password: "",
    new_password_confirmation: "",
  });
  const [passwordMsg, setPasswordMsg] = useState(null);
  const [savingPassword, setSavingPassword] = useState(false);

  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState("");
  const [deleting, setDeleting] = useState(false);

  async function handleProfileSubmit(e) {
    e.preventDefault();
    setProfileMsg(null);
    setSavingProfile(true);
    try {
      await updateProfileRequest({ name: name.trim() });
      setProfileMsg({ tone: "success", text: "Profile updated." });
    } catch (err) {
      setProfileMsg({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not update profile.",
      });
    } finally {
      setSavingProfile(false);
    }
  }

  async function handlePasswordSubmit(e) {
    e.preventDefault();
    setPasswordMsg(null);
    setSavingPassword(true);
    try {
      await changePasswordRequest(passwords);
      setPasswords({
        current_password: "",
        new_password: "",
        new_password_confirmation: "",
      });
      setPasswordMsg({ tone: "success", text: "Password updated successfully." });
    } catch (err) {
      setPasswordMsg({
        tone: "error",
        text: err.response?.data?.error?.message || "Could not update password.",
      });
    } finally {
      setSavingPassword(false);
    }
  }

  async function handleDeleteAccount(e) {
    e.preventDefault();
    setDeleteError("");
    setDeleting(true);
    try {
      await deleteAccountRequest(deletePassword);
      await logout();
      navigate("/", { replace: true });
    } catch (err) {
      setDeleteError(
        err.response?.data?.error?.message || "Could not delete account."
      );
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold text-ink sm:text-3xl">Profile</h1>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">Account Details</h2>
        {profileMsg && (
          <Toast
            tone={profileMsg.tone}
            message={profileMsg.text}
            onDismiss={() => setProfileMsg(null)}
          />
        )}
        <form onSubmit={handleProfileSubmit} className="space-y-4">
          <Input
            label="Full name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <Input label="Email" value={user?.email || ""} disabled />
          <Button type="submit" loading={savingProfile}>
            Save changes
          </Button>
        </form>
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold text-ink">Change Password</h2>
        {passwordMsg && (
          <Toast
            tone={passwordMsg.tone}
            message={passwordMsg.text}
            onDismiss={() => setPasswordMsg(null)}
          />
        )}
        <form onSubmit={handlePasswordSubmit} className="space-y-4">
          <Input
            label="Current password"
            type="password"
            required
            value={passwords.current_password}
            onChange={(e) =>
              setPasswords({ ...passwords, current_password: e.target.value })
            }
          />
          <Input
            label="New password"
            type="password"
            required
            hint="Minimum 8 characters."
            value={passwords.new_password}
            onChange={(e) =>
              setPasswords({ ...passwords, new_password: e.target.value })
            }
          />
          <Input
            label="Confirm new password"
            type="password"
            required
            value={passwords.new_password_confirmation}
            onChange={(e) =>
              setPasswords({
                ...passwords,
                new_password_confirmation: e.target.value,
              })
            }
          />
          <Button type="submit" loading={savingPassword}>
            Update password
          </Button>
        </form>
      </Card>

      <Card className="space-y-3 border-error/30">
        <h2 className="text-lg font-semibold text-error">Delete Account</h2>
        <p className="text-sm text-muted">
          Permanently remove your account and all recorded periods, symptoms,
          moods, journal entries, reminders, and chat history.
        </p>
        <Button variant="danger" onClick={() => setDeleteOpen(true)}>
          Delete my account
        </Button>
      </Card>

      <Modal
        isOpen={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Confirm Account Deletion"
      >
        <form onSubmit={handleDeleteAccount} className="space-y-4">
          <p className="text-sm text-muted">
            Enter your password to permanently delete your account and all data.
          </p>
          <Input
            label="Password"
            type="password"
            required
            value={deletePassword}
            onChange={(e) => setDeletePassword(e.target.value)}
            error={deleteError}
          />
          <div className="flex justify-end gap-3">
            <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" loading={deleting}>
              Permanently delete
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
