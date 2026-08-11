#!/usr/bin/env python3
import sys
import argparse
from pathlib import Path

from boolparser import BooleanAction

# ---------------------------------------------------------------------------
# Import DownloadManager whether this script is executed as a module inside
# the ifetch package or run directly via `python ifetch/cli.py`.
# ---------------------------------------------------------------------------

if __package__ in (None, ""):
    # Running as a standalone script: add project root to path and import absolute
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    from ifetch.downloader import DownloadManager  # type: ignore
else:
    # Running as part of package (python -m ifetch.cli)
    from .downloader import DownloadManager  # type: ignore


def main():
    parser = argparse.ArgumentParser(
        description='Sync files/folders from iCloud Drive locally with resume, diff, and parallel downloads.'
    )
    parser.add_argument(
        'icloud_path',
        nargs='?',
        default=None,
        help='Remote iCloud Drive path (e.g., "Documents/MyFolder"). Required unless --list-shared is supplied.'
    )
    parser.add_argument(
        'local_path',
        nargs='?',
        default='.',
        help='Local destination directory (default: current directory)'
    )
    parser.add_argument(
        '--email',
        help='iCloud account email (can also use ICLOUD_EMAIL environment variable)'
    )
    parser.add_argument(
        '--max-workers',
        type=int,
        default=4,
        help='Maximum number of concurrent downloads (default: 4)'
    )
    parser.add_argument(
        '--max-retries',
        type=int,
        default=3,
        help='Maximum number of retry attempts for failed chunks (default: 3)'
    )
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=1024*1024,
        help='Chunk size in bytes for differential downloads (default: 1MB)'
    )
    parser.add_argument(
        '--log-file',
        help='Path to a file to save structured JSON logs'
    )
    parser.add_argument(
        '--list',
        dest='list_only',
        action='store_true',
        help='List directory contents instead of downloading'
    )

    parser.add_argument(
        '--list-shared',
        dest='list_shared',
        action='store_true',
        help='List top-level items that have been shared with you'
    )

    parser.add_argument(
        '--profile',
        help='Profile name from ~/.ifetch_profiles.json to use for include/exclude patterns'
    )

    parser.add_argument(
        '--profile-file',
        dest='profile_file',
        help='Custom path to a profile JSON file (overrides default ~/.ifetch_profiles.json)'
    )
    

    parser.add_argument(
        '--archive',
        #action='store_true',
        action=BooleanAction, nargs='?', default=False, const=True,
        dest='archive_files',
        #default='false',
        help='enable archiving of files for file versioning & rollback features'
    )
    parser.set_defaults(archive_files=False)

    parser.add_argument(
        '--use-delta-updates',
        #action='store_true',
        action=BooleanAction, nargs='?', default=False, const=True,
        dest='use_delta_updates',
        #default='false',
        help='enable differential backups'
    )
    parser.set_defaults(use_delta_updates=False)

    parser.add_argument(
        '--resume-downloads',
        #action='store_true',
        action=BooleanAction, nargs='?', default=False, const=True,
        dest='resume_downloads',
        #default='false',
        help='enable resumable downloads'
    )
    parser.set_defaults(resume_downloads=False)

    parser.add_argument(
        '--cookie-folder',
        help='Custom path to cookie folder for authentication session management',
        default=None
    )

    args = parser.parse_args()
    
    try:
        # Create a progress banner
        print("=" * 70)
        print(f"iCloud Drive Downloader")
        if args.icloud_path:
            print(f"Remote Path: {args.icloud_path}")
        print(f"Local Path: {args.local_path}")
        print(f"Parallel Workers: {args.max_workers}")
        if args.cookie_folder:
            print(f"Using custom cookie folder: {args.cookie_folder}")
        else:
            print(f"Using default cookie folder (or environment variable ICLOUD_COOKIE_PATH if set)")
        print("=" * 70)

        # Load profile patterns
        from ifetch.profiles import ProfileManager  # local import to avoid overhead if unused

        pm = None
        if args.profile:
            from pathlib import Path as _P
            cfg_path = _P(args.profile_file).expanduser() if args.profile_file else None
            pm = ProfileManager(args.profile, config_path=cfg_path)  # type: ignore[arg-type]
        include_pats, exclude_pats = pm.get_patterns() if pm else ([], [])

        # Initialize the downloader
        downloader = DownloadManager(
            email=args.email,
            max_workers=args.max_workers,
            max_retries=args.max_retries,
            chunk_size=args.chunk_size,
            include_patterns=include_pats,
            exclude_patterns=exclude_pats,
            archive_files=args.archive_files,
            use_delta_updates=args.use_delta_updates,
            resume_downloads=args.resume_downloads,
            cookie_folder=args.cookie_folder
        )

        # Authenticate (will prompt for password if needed)
        print("Authenticating with iCloud...")
        downloader.authenticate()
        print("Authentication successful!")

        ### print('just authenticating. stop here')
        ### sys.exit(86)

        # Perform the requested operation
        if args.list_shared:
            print("\nListing top-level shared items:")
            print("-" * 50)
            downloader.list_shared_roots()
        elif args.list_only:
            print(f"\nListing contents of '{args.icloud_path}':")
            print("-" * 50)
            downloader.list_contents(args.icloud_path)
        else:
            if not args.icloud_path:
                raise ValueError("icloud_path is required unless using --list-shared")
            print(f"\nDownloading from '{args.icloud_path}' to '{args.local_path}'")
            print("This may take some time depending on the size of the content...")
            downloader.download(
                args.icloud_path,
                args.local_path,
                log_file=args.log_file
            )

            # Show a summary after download completes
            summary = downloader.generate_summary_report()["summary"]
            print("\nDownload Summary:")
            print(f"- Total files: {summary['total_files']}")
            print(f"- Successfully downloaded: {summary['successful']}")
            print(f"- Failed: {summary['failed']}")
            print(f"- Total data transferred: {summary['total_bytes_transferred'] / (1024*1024):.2f} MB")
            print(f"- Changed chunks: {summary['total_changed_chunks']}")
            print(f"\nDetailed report saved to '{args.local_path}/download_report.json'")

    except KeyboardInterrupt:
        print("\nOperation cancelled by user.", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print("\nOperation completed.")

if __name__ == '__main__':
    main()
