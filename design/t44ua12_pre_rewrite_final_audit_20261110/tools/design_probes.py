"""Synthetic design probes for R1/R2/R4 (temp dirs + new synthetic SQLite only; never touches the formal db)."""
import os, sqlite3, tempfile, subprocess, json
out = {}
# R2: sqlite via /proc/self/fd/<dirfd>/<name>, companions land in the fd-pinned directory even after the path is renamed away
d = tempfile.mkdtemp(prefix="r2probe_"); sub = os.path.join(d, "p"); os.mkdir(sub)
fd = os.open(sub, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
os.rename(sub, os.path.join(d, "moved")); os.symlink("/nonexistent-target", sub)   # path now swapped for a symlink
fdpath = f"/proc/self/fd/{fd}/t.db"
c = sqlite3.connect(fdpath); c.execute("PRAGMA journal_mode=WAL"); c.execute("create table t(x)"); c.execute("insert into t values(1)"); c.commit()
out["R2_files_in_pinned_dir_while_open"] = sorted(os.listdir(os.path.join(d, "moved")))
c.close()
out["R2_files_in_pinned_dir_after_close"] = sorted(os.listdir(os.path.join(d, "moved")))
out["R2_symlink_target_untouched"] = not os.path.exists("/nonexistent-target")
try:
    os.open("p", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=os.open(d, os.O_RDONLY))
    out["R2_O_NOFOLLOW_rejects_symlinked_component"] = False
except OSError as e:
    out["R2_O_NOFOLLOW_rejects_symlinked_component"] = e.__class__.__name__
os.close(fd)
# R4: os.link never overwrites; os.rename onto existing empty dir DOES replace it
e = tempfile.mkdtemp(prefix="r4probe_"); open(os.path.join(e, "a"), "w").close(); open(os.path.join(e, "b"), "w").close()
try:
    os.link(os.path.join(e, "a"), os.path.join(e, "b")); out["R4_link_overwrites"] = True
except FileExistsError:
    out["R4_link_overwrites"] = False
os.mkdir(os.path.join(e, "src")); os.mkdir(os.path.join(e, "dst"))
try:
    os.rename(os.path.join(e, "src"), os.path.join(e, "dst")); out["R4_rename_replaces_existing_empty_dir"] = True
except OSError:
    out["R4_rename_replaces_existing_empty_dir"] = False
out["R4_os_has_renameat2_noreplace"] = hasattr(os, "RENAME_NOREPLACE")
print(json.dumps(out, indent=1))
