"""Adapt the checksum-pinned Adminer 6.3.1 MySQL build for Pelican."""


def build(data: bytes) -> bytes:
    def replace_once(before: bytes, after: bytes = b'') -> None:
        nonlocal data
        if data.count(before) != 1:
            raise ValueError(f'Unexpected upstream Adminer layout: {before[:90]!r}')
        data = data.replace(before, after, 1)

    def remove_block(start: bytes, following: bytes) -> None:
        if data.count(start) != 1:
            raise ValueError(f'Unexpected upstream Adminer layout: {start!r}')
        first = data.index(start)
        last = data.index(following, first + len(start))
        replace_once(data[first:last])

    # Multi-table CSV previously depended on TAR. Reject it before output headers.
    replace_once(
        b'$ud=dump_headers((count($T)==1?key($T):DB),($sa||count($T)>1));$sf=preg_match(\'~sql~\',$_POST["format"]);',
        b'$sf=preg_match(\'~sql~\',$_POST["format"]);'
        b'if(!$sf&&($sa||count($T)>1)){http_response_code(400);'
        b'echo "Export one table at a time in this format, or select SQL.";exit;}'
        b'dump_headers((count($T)==1?key($T):DB),($sa||count($T)>1));',
    )
    replace_once(b'if($Vh!="text"||$I=="tar"){', b'if($Vh!="text"){')
    replace_once(b'?"sql":($Pg?"tar":"csv"));', b'?"sql":"csv");')
    replace_once(
        b'($ud=="tar"?"application/x-tar":($ud=="sql"||$Vh!="file"?"text/plain":"text/csv")."; charset=utf-8")))',
        b'($ud=="sql"||$Vh!="file"?"text/plain":"text/csv")."; charset=utf-8"))',
    )
    remove_block(b'function\ntar_file(', b'function\n')
    remove_block(b'class\nTmpFile{', b'if($_GET["select"]!=""')
    replace_once(b"$Al=null;if($ud==\"tar\"){$Al=new\nTmpFile;ob_start([$Al,'write'],1e5);}")
    replace_once(b'if($ud=="tar"){ob_end_flush();tar_file((DB!=""?"":"$g/")."$A.csv",$Al);}elseif($sf)', b'if($sf)')
    replace_once(b'if($ud=="tar")echo\npack("x1024");')

    # Pelican supplies credentials on each request. Retain the session password
    # path (adminer_key), but remove the native login and remember-me paths.
    remove_block(b'file_open_lock($l){', b'first(array$Aa)')
    remove_block(b'password_file($Ob){', b'rand_string(){')
    replace_once(b'permanentLogin($Ob=false){return\npassword_file($Ob);}', b'permanentLogin($Ob=false){return "";}')
    replace_once(b',checkbox("auth[permanent]",1,$_COOKIE["adminer_permanent"],lang(43))."\\n"')
    remove_block(b'$vi=[];if($_COOKIE["adminer_permanent"])', b'function\npassword_required(')
    remove_block(b'$Ea=$_POST["auth"];', b'elseif($_POST["logout"]')
    replace_once(b'elseif($_POST["logout"]&&(!$_SESSION["token"]||verify_token()))',
                 b'if($_POST["logout"]&&(!$_SESSION["token"]||verify_token()))')
    remove_block(b'elseif($vi&&!$_SESSION["pwds"])', b'function\nauth_error(')
    clear_permanent = b'unset_permanent($vi);'
    if data.count(clear_permanent) != 3:
        raise ValueError('Unexpected upstream Adminer permanent login cleanup')
    data = data.replace(clear_permanent, b'')
    replace_once(b'auth_error($i,array&$vi,$lf=true)', b'auth_error($i,$status=403)')
    replace_once(b'header("HTTP/1.1 403 Forbidden");if(($_COOKIE[$hk]||$_GET[$hk])',
                 b'http_response_code($status);if($status==403&&($_COOKIE[$hk]||$_GET[$hk])')
    replace_once(b'elseif($lf&&($E=get_password())!==null){restart_session();add_invalid_login();',
                 b'elseif($status==403&&($E=get_password())!==null){restart_session();')
    replace_once(b'auth_error($i,$vi);', b'auth_error($i);')

    # Check before connecting; record only failed connections, not rejected
    # sessions or successful queries. Do not retry on a cache failure.
    replace_once(b'check_invalid_login($vi);$Rb=adminer()->credentials();$e=Driver::connect($Rb[0],$Rb[1],$Rb[2]);if(is_object($e))',
                 b'$failures=\\pelican_adminer_connection_failures();\n'
                 b'$retry=$failures->retryAfter();\n'
                 b'if($retry>0){header("Retry-After: $retry");auth_error(lang(107,ceil($retry/60)),429);}\n'
                 b'$Rb=adminer()->credentials();$e=Driver::connect($Rb[0],$Rb[1],$Rb[2]);\n'
                 b'if(!is_object($e))$failures->recordFailure();\n'
                 b'if(is_object($e))')
    return data
