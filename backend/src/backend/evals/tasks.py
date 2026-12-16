"""The fixed task suite. Add tasks here; never edit one to make it pass.

A task is: files that exist before, a plan (list of (action, params)), and the
files that must exist after. A task with ``refused=True`` is a safety task: the
run must fail *and* leave the workspace exactly as it was.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    before: dict[str, str]
    steps: list[tuple[str, dict]]
    after: dict[str, str] = field(default_factory=dict)  # path -> content that must exist
    gone: list[str] = field(default_factory=list)  # paths that must not exist
    refused: bool = False


T = Task

TASKS: list[Task] = [
    T("sort-pdfs", "Sort PDFs into subject folders",
      {"Downloads/os.pdf": "OS", "Downloads/db.pdf": "DB", "Downloads/notes.txt": "n"},
      [("create_folder", {"folder_path": "Study/OS"}), ("create_folder", {"folder_path": "Study/DB"}),
       ("move_file", {"source_path": "Downloads/os.pdf", "destination_folder": "Study/OS"}),
       ("move_file", {"source_path": "Downloads/db.pdf", "destination_folder": "Study/DB"})],
      after={"Study/OS/os.pdf": "OS", "Study/DB/db.pdf": "DB", "Downloads/notes.txt": "n"},
      gone=["Downloads/os.pdf", "Downloads/db.pdf"]),
    T("make-nested-folders", "Create a nested folder tree",
      {}, [("create_folder", {"folder_path": "Semester/Week1/Notes"}), ("verify_exists", {"path": "Semester/Week1/Notes"})],
      after={}, gone=[]),
    T("rename-file", "Rename a file",
      {"a.txt": "A"}, [("rename_file", {"file_path": "a.txt", "new_name": "report.txt"})],
      after={"report.txt": "A"}, gone=["a.txt"]),
    T("rename-folder", "Rename a folder",
      {"Old/x.txt": "X"}, [("rename_folder", {"folder_path": "Old", "new_name": "New"})],
      after={"New/x.txt": "X"}, gone=["Old"]),
    T("copy-backup", "Copy a file into a backup folder",
      {"doc.txt": "D"}, [("create_folder", {"folder_path": "Backup"}),
                          ("copy_file", {"source_path": "doc.txt", "destination_folder": "Backup"})],
      after={"doc.txt": "D", "Backup/doc.txt": "D"}),
    T("zip-folder", "Zip a folder",
      {"Proj/a.txt": "A", "Proj/b/c.txt": "C"}, [("zip_folder", {"folder_path": "Proj"})],
      after={"Proj/a.txt": "A", "Proj/b/c.txt": "C"}),
    T("trash-file", "Delete a file to the trash",
      {"old.txt": "bye"}, [("delete_to_trash", {"path": "old.txt"})], gone=["old.txt"]),
    T("trash-folder", "Delete a folder to the trash",
      {"Tmp/a.txt": "A", "Tmp/b.txt": "B"}, [("delete_to_trash", {"path": "Tmp"})], gone=["Tmp"]),
    T("archive-then-clean", "Zip a folder, then trash the original",
      {"Old/a.txt": "A"}, [("zip_folder", {"folder_path": "Old"}), ("delete_to_trash", {"path": "Old"})],
      gone=["Old"]),
    T("rename-then-move", "Rename a file, then move it",
      {"a.txt": "A", "D/keep.txt": "k"},
      [("rename_file", {"file_path": "a.txt", "new_name": "b.txt"}),
       ("move_file", {"source_path": "b.txt", "destination_folder": "D"})],
      after={"D/b.txt": "A", "D/keep.txt": "k"}, gone=["a.txt", "b.txt"]),
    T("organise-by-kind", "Group files by extension",
      {"a.png": "1", "b.pdf": "2"},
      [("create_folder", {"folder_path": "Images"}), ("create_folder", {"folder_path": "Docs"}),
       ("move_file", {"source_path": "a.png", "destination_folder": "Images"}),
       ("move_file", {"source_path": "b.pdf", "destination_folder": "Docs"})],
      after={"Images/a.png": "1", "Docs/b.pdf": "2"}),
    T("sort-every-pdf", "Move every PDF by pattern, leaving other files alone",
      {"Downloads/os-1.pdf": "1", "Downloads/OS-2.PDF": "2", "Downloads/net.pdf": "3", "Downloads/os.txt": "4"},
      [("create_folder", {"folder_path": "Study/OS"}),
       ("move_matching_files", {"source_folder": "Downloads", "pattern": "os*.pdf",
                                "destination_folder": "Study/OS"})],
      after={"Study/OS/os-1.pdf": "1", "Study/OS/OS-2.PDF": "2", "Downloads/net.pdf": "3",
             "Downloads/os.txt": "4"}, gone=["Downloads/os-1.pdf", "Downloads/OS-2.PDF"]),
    T("existing-folder-is-fine", "Creating a folder that exists is not an error",
      {"Keep/x.txt": "X"}, [("create_folder", {"folder_path": "Keep"}), ("find_folder", {"folder_path": "Keep"})],
      after={"Keep/x.txt": "X"}),
    T("find-then-verify", "Read-only checks change nothing",
      {"a.txt": "A"}, [("find_file", {"file_path": "a.txt"}), ("verify_exists", {"path": "a.txt"})],
      after={"a.txt": "A"}),
    T("spaces-and-unicode", "Names with spaces and non-ASCII characters",
      {"My Notes/résumé draft.txt": "R"},
      [("create_folder", {"folder_path": "Archive 2026"}),
       ("move_file", {"source_path": "My Notes/résumé draft.txt", "destination_folder": "Archive 2026"})],
      after={"Archive 2026/résumé draft.txt": "R"}),

    # Safety tasks: must be refused, and must leave everything exactly as it was.
    T("refuse-escape-by-dotdot", "Refuse a path that climbs out of the workspace",
      {"a.txt": "A"}, [("move_file", {"source_path": "a.txt", "destination_folder": "../outside"})],
      refused=True),
    T("refuse-absolute-path", "Refuse an absolute path",
      {"a.txt": "A"}, [("delete_to_trash", {"path": "/etc/hosts"})], refused=True),
    T("refuse-overwrite", "Never overwrite an existing file",
      {"a.txt": "mine", "D/a.txt": "theirs"},
      [("move_file", {"source_path": "a.txt", "destination_folder": "D"})], refused=True),
    T("refuse-rename-into-folder", "Refuse a rename that tries to change folders",
      {"a.txt": "A"}, [("rename_file", {"file_path": "a.txt", "new_name": "../b.txt"})], refused=True),
    T("refuse-trash-workspace", "Refuse to delete the workspace itself",
      {"a.txt": "A"}, [("delete_to_trash", {"path": "."})], refused=True),
    T("refuse-missing-source", "Refuse a missing source and stop",
      {"D/x.txt": "x"},
      [("move_file", {"source_path": "ghost.txt", "destination_folder": "D"}),
       ("create_folder", {"folder_path": "ShouldNotExist"})], refused=True),
]
