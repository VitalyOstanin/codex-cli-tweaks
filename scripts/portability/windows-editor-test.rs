#[cfg(all(test, windows))]
#[test]
fn windows_code_cmd_opens_files_and_editor_positions() {
    use std::fs;
    use std::path::PathBuf;
    use std::time::Duration;
    use std::time::Instant;

    let capture = PathBuf::from(std::env::var_os("CCT_EDITOR_CAPTURE").unwrap());
    let project = tempfile::tempdir().unwrap();
    let path = project.path().join("sample file.rs");
    fs::write(&path, "fn main() {}\n").unwrap();
    let mut url = url::Url::from_file_path(&path).unwrap();
    for location in [None, Some(":12:3")] {
        url.set_fragment(location);
        open_transcript_link(url.as_str()).unwrap();
        let deadline = Instant::now() + Duration::from_secs(5);
        loop {
            if let Ok(args) = fs::read_to_string(&capture) {
                if args.ends_with('\n') {
                    assert!(args.contains("sample file.rs"), "{args}");
                    if location.is_some() {
                        assert!(args.starts_with("--goto "), "{args}");
                        assert!(args.contains("sample file.rs:12:3"), "{args}");
                    } else {
                        assert!(!args.starts_with("--goto "), "{args}");
                    }
                    break;
                }
            }
            assert!(Instant::now() < deadline, "The code.cmd shim did not run");
            std::thread::sleep(Duration::from_millis(25));
        }
        fs::remove_file(&capture).unwrap();
    }
}
