<?php
declare(strict_types=1);
require __DIR__.'/data.php';
ini_set('session.use_strict_mode','1');
session_set_cookie_params(['httponly'=>true,'samesite'=>'Strict','secure'=>!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS']!=='off']);
session_start();
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header("Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' https:; object-src 'none'; base-uri 'none'; form-action 'self'");
$_SESSION['csrf'] ??= bin2hex(random_bytes(32));
function e(string $s): string {return htmlspecialchars($s,ENT_QUOTES,'UTF-8');}
function redirect_home(): never {header('Location: ./');exit;}
$error='';
if($_SERVER['REQUEST_METHOD']==='POST'){
    if(!hash_equals($_SESSION['csrf'],(string)($_POST['csrf']??''))){http_response_code(403);exit('Forbidden');}
    $action=$_POST['action']??'';
    if($action==='login'){
        $login=(string)($_POST['login']??'');
        $pass=(string)($_POST['password']??'');
        $expected=match($login){'Admin'=>getenv('ADMIN_PASSWORD'),'User'=>getenv('USER_PASSWORD'),default=>false};
        if(is_string($expected)&&$expected!==''&&hash_equals($expected,$pass)){
            session_regenerate_id(true);$_SESSION=['role'=>$login,'csrf'=>bin2hex(random_bytes(32))];redirect_home();
        }
        $error='Неверный логин или пароль.';
    }elseif($action==='logout'){$_SESSION=[];session_destroy();redirect_home();}
    elseif($action==='source'){
        if(($_SESSION['role']??'')!=='Admin'){http_response_code(403);exit('Forbidden');}
        if(!in_array($_POST['enabled']??'',['0','1'],true)){http_response_code(400);exit('Bad request');}
        try{sources_access((int)($_POST['id']??0),$_POST['enabled']==='1');}
        catch(InvalidArgumentException $ex){http_response_code(400);exit('Unknown source');}
        header('Location: ?page=sources');exit;
    }else{http_response_code(400);exit('Bad request');}
}
$role=$_SESSION['role']??'';
$page=$_GET['page']??'feed';
if($page==='sources' && $role!=='Admin'){http_response_code(403);exit('Доступ запрещён');}
$csrf=e($_SESSION['csrf']);
?><!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ПУЛЬС — новости на слух</title><link rel="stylesheet" href="style.css"><script src="app.js" defer></script></head><body>
<?php if(!$role): ?>
<main class="login"><form method="post" class="login-card"><div class="brand"><span class="logo">◉</span> ПУЛЬС</div><p class="muted">Новости на слух</p><h1>Вход в систему</h1><input type="hidden" name="csrf" value="<?=$csrf?>"><input type="hidden" name="action" value="login"><label>Логин<input name="login" autocomplete="username" required autofocus></label><label>Пароль<input type="password" name="password" autocomplete="current-password" required></label><?php if($error):?><p class="error" role="alert"><?=e($error)?></p><?php endif;?><button class="primary">Войти</button><small>Среда разработки · MVP 0.1</small></form></main>
<?php else: ?>
<header class="sticky"><div class="nav"><a class="brand" href="./"><span class="logo">◉</span> ПУЛЬС</a><nav><a href="./" class="<?=$page==='feed'?'active':''?>">Новости</a><?php if($role==='Admin'):?><a href="?page=sources" class="<?=$page==='sources'?'active':''?>">Источники</a><?php endif;?></nav><span class="role"><?=e($role)?></span><form method="post"><input type="hidden" name="csrf" value="<?=$csrf?>"><button name="action" value="logout" class="quiet">Выйти</button></form></div>
<?php if($page!=='sources'): ?><section class="player" aria-label="Аудиоплеер"><div class="controls"><button id="prev" aria-label="Предыдущая">⏮</button><button id="play" class="play" aria-label="Воспроизвести">▶</button><button id="next" aria-label="Следующая">⏭</button></div><div class="now"><small>СЕЙЧАС В ПЛЕЕРЕ</small><button id="now-title" class="title-link"></button><div class="timeline"><progress id="progress" max="100" value="0"></progress><small id="status">Готово</small></div></div><select id="speed" aria-label="Скорость"><option value="1">1×</option><option value="1.25">1,25×</option><option value="1.5">1,5×</option><option value="2">2×</option></select></section><?php endif;?></header>
<?php if($page==='sources'):?><main class="content"><p class="eyebrow">АДМИНИСТРИРОВАНИЕ</p><h1>Источники</h1><p class="muted">Управление доступностью источников для будущего парсера.</p><section class="table-wrap"><table><thead><tr><th>Название</th><th>Статус</th></tr></thead><tbody><?php foreach(sources_access() as $s):?><tr><td><?=e($s['name'])?></td><td><form method="post"><input type="hidden" name="csrf" value="<?=$csrf?>"><input type="hidden" name="action" value="source"><input type="hidden" name="id" value="<?=$s['id']?>"><button class="switch <?=$s['enabled']?'on':''?>" name="enabled" value="<?=$s['enabled']?'0':'1'?>" role="switch" aria-checked="<?=$s['enabled']?'true':'false'?>"><?=$s['enabled']?'Включён':'Выключен'?></button></form></td></tr><?php endforeach;?></tbody></table></section></main>
<?php else:?><main class="content"><p class="eyebrow">ВАШ ИНФОРМАЦИОННЫЙ ПОТОК</p><h1>Новости</h1><p class="muted">Демонстрационная лента · озвучка браузером</p><div class="list-heading">Последние новости <span id="count"></span></div><div id="feed"><?php foreach(news_list() as $i=>$n):?><article class="news" data-index="<?=$i?>" data-title="<?=e($n['title'])?>" data-text="<?=e($n['text'])?>" data-source="<?=e($n['source'])?>" data-audio="<?=e($n['audio_url']??'')?>"><div class="meta"><?=e($n['source'])?> <span>·</span> <?=e($n['time'])?></div><button class="headline"><?=e($n['title'])?></button><p class="excerpt"><?=e($n['text'])?></p><div class="actions"><button class="listen">▶ Слушать</button><button class="reaction" aria-label="Нравится" aria-pressed="false">♡ Нравится</button><button class="reaction" aria-label="Не нравится" aria-pressed="false">− Не нравится</button></div></article><?php endforeach;?></div></main><dialog id="article"><div class="modal-head"><span id="modal-source" class="eyebrow"></span><button id="close" aria-label="Закрыть">✕</button></div><h2 id="modal-title"></h2><p id="modal-text"></p><button id="modal-play" class="primary">▶ Слушать новость</button></dialog><?php endif;?>
<?php endif;?></body></html>
