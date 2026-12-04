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
$today=news_today();
$day=news_date($_GET['date']??null);
function page_url(string $page,string $day): string {return '?'.http_build_query(['page'=>$page,'date'=>$day]);}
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
        header('Location: '.page_url('sources',news_date($_POST['date']??null)));exit;
    }elseif($action==='news_status'){
        if(($_SESSION['role']??'')!=='Admin'){http_response_code(403);exit('Forbidden');}
        $op=$_POST['operation']??'';$id=filter_var($_POST['id']??null,FILTER_VALIDATE_INT,['options'=>['min_range'=>1]]);
        $postDay=news_date($_POST['date']??null);
        if($id===false||!in_array($op,['publish','withdraw'],true)){http_response_code(400);exit('Bad request');}
        try{news_storage($id,$op,$postDay);$_SESSION['notice']=$op==='publish'?'Новость опубликована.':'Новость снята с публикации.';}
        catch(InvalidArgumentException $ex){http_response_code(400);exit('Unknown news');}
        catch(DomainException $ex){$_SESSION['notice']='Статус уже изменился. Проверьте актуальный список.';}
        header('Location: '.page_url('manage',$postDay));exit;
    }else{http_response_code(400);exit('Bad request');}
}
$role=$_SESSION['role']??'';
$page=$_GET['page']??'feed';
if(!in_array($page,['feed','sources','manage'],true)){$page='feed';}
if(in_array($page,['sources','manage'],true) && $role!=='Admin'){http_response_code(403);exit('Доступ запрещён');}
$csrf=e($_SESSION['csrf']);
$items=$role&&$page!=='sources'?news_list($day,$page==='manage'):[];
$notice=$_SESSION['notice']??'';unset($_SESSION['notice']);
$displayDay=DateTimeImmutable::createFromFormat('!Y-m-d',$day)->format('d.m.Y');
?><!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ПУЛЬС — новости на слух</title><link rel="stylesheet" href="style.css"><script src="app.js" defer></script></head><body>
<?php if(!$role): ?>
<main class="login"><form method="post" class="login-card"><div class="brand"><span class="logo">◉</span> ПУЛЬС</div><p class="muted">Новости на слух</p><h1>Вход в систему</h1><input type="hidden" name="csrf" value="<?=$csrf?>"><input type="hidden" name="action" value="login"><label>Логин<input name="login" autocomplete="username" required autofocus></label><label>Пароль<input type="password" name="password" autocomplete="current-password" required></label><?php if($error):?><p class="error" role="alert"><?=e($error)?></p><?php endif;?><button class="primary">Войти</button><small>Среда разработки · MVP 0.2</small></form></main>
<?php else: ?>
<header class="sticky"><div class="nav"><a class="brand" href="<?=e(page_url('feed',$day))?>"><span class="logo">◉</span> ПУЛЬС</a><nav aria-label="Разделы"><a href="<?=e(page_url('feed',$day))?>" class="<?=$page==='feed'?'active':''?>">Новости</a><?php if($role==='Admin'):?><a href="<?=e(page_url('manage',$day))?>" class="<?=$page==='manage'?'active':''?>"><span class="nav-long">Управление новостями</span><span class="nav-short">Управление</span></a><a href="<?=e(page_url('sources',$day))?>" class="<?=$page==='sources'?'active':''?>">Источники</a><?php endif;?></nav><span class="role"><?=e($role)?></span><form method="post"><input type="hidden" name="csrf" value="<?=$csrf?>"><button name="action" value="logout" class="quiet">Выйти</button></form></div>
<?php if($page!=='sources'):?>
<div class="header-tools">
<section class="player" aria-label="Аудиоплеер"><div class="controls"><button id="prev" aria-label="Предыдущая">⏮</button><button id="play" class="play" aria-label="Воспроизвести">▶</button><button id="next" aria-label="Следующая">⏭</button></div><div class="now"><small>СЕЙЧАС В ПЛЕЕРЕ</small><button id="now-title" class="title-link"><?=$items?e($items[0]['title']):'Нет новостей'?></button><div class="timeline"><progress id="progress" max="100" value="0"></progress><small id="status"><?=$items?'Готово':'Пусто'?></small></div></div><select id="speed" aria-label="Скорость"><option value="1">1×</option><option value="1.25">1,25×</option><option value="1.5">1,5×</option><option value="2">2×</option></select></section>
<form class="date-picker" method="get" action="./"><input type="hidden" name="page" value="<?=e($page)?>"><label for="news-date">Дата новостей</label><div class="date-row"><input id="news-date" type="date" name="date" value="<?=e($day)?>" required aria-label="Дата новостей"><button type="submit" title="Показать выбранный день">Показать</button></div><a class="today-link" href="<?=e(page_url($page,$today))?>">Сегодня</a></form>
</div>
<?php endif;?></header>
<?php if($page==='sources'):?><main class="content"><p class="eyebrow">АДМИНИСТРИРОВАНИЕ</p><h1>Источники</h1><p class="muted">Управление доступностью источников для будущего парсера.</p><section class="table-wrap"><table><thead><tr><th>Название</th><th>Статус</th></tr></thead><tbody><?php foreach(sources_access() as $s):?><tr><td><?=e($s['name'])?></td><td><form method="post"><input type="hidden" name="csrf" value="<?=$csrf?>"><input type="hidden" name="action" value="source"><input type="hidden" name="date" value="<?=e($day)?>"><input type="hidden" name="id" value="<?=$s['id']?>"><button class="switch <?=$s['enabled']?'on':''?>" name="enabled" value="<?=$s['enabled']?'0':'1'?>" role="switch" aria-checked="<?=$s['enabled']?'true':'false'?>"><?=$s['enabled']?'Включён':'Выключен'?></button></form></td></tr><?php endforeach;?></tbody></table></section></main>
<?php else:?>
<main class="content">
<p class="eyebrow"><?=$page==='manage'?'АДМИНИСТРИРОВАНИЕ':'ВАШ ИНФОРМАЦИОННЫЙ ПОТОК'?></p>
<h1><?=$page==='manage'?'Управление новостями':'Новости'?></h1>
<p class="muted"><?=e($displayDay)?> · <?=$page==='manage'?'Проверка, согласование и публикация':'Демонстрационная лента · озвучка браузером'?></p>
<?php if($notice):?><p class="notice" role="status"><?=e($notice)?></p><?php endif;?>
<?php if($page==='manage'):?>
<div class="summary" aria-label="Статусы за выбранный день">
<?php foreach(['pending','published','withdrawn'] as $state):?>
<span class="news-status <?=e($state)?>"><?=e(news_status_label($state))?>: <?=count(array_filter($items,fn($n)=>$n['status']===$state))?></span>
<?php endforeach;?>
</div>
<?php endif;?>
<div class="list-heading"><span><?=$page==='manage'?'Все материалы за день':'Опубликованные новости'?></span><span id="count"><?=count($items)?> материалов</span></div>
<?php if(!$items):?><section class="empty-state"><h2>Нет новостей за выбранную дату</h2><p class="muted">Выберите другой день в календаре.</p><a class="today-link" href="<?=e(page_url($page,$today))?>">Перейти к сегодняшнему дню</a></section><?php endif;?>
<div id="feed">
<?php foreach($items as $i=>$n):?>
<article class="news" data-index="<?=$i?>" data-title="<?=e($n['title'])?>" data-text="<?=e($n['text'])?>" data-source="<?=e($n['source'])?>" data-audio="<?=e($n['audio_url']??'')?>">
<div class="meta"><?=e($n['source'])?> <span>·</span> <?=e($n['time'])?><?php if($page==='manage'):?><span class="news-status <?=e($n['status'])?>"><?=e(news_status_label($n['status']))?></span><?php endif;?></div>
<button class="headline"><?=e($n['title'])?></button><p class="excerpt"><?=e($n['text'])?></p>
<div class="actions"><button class="listen">▶ Слушать</button>
<?php if($page==='feed'):?>
<button class="reaction" aria-label="Нравится" aria-pressed="false">♡ Нравится</button><button class="reaction" aria-label="Не нравится" aria-pressed="false">− Не нравится</button>
<?php else:?>
<form class="moderation-action" method="post"><input type="hidden" name="csrf" value="<?=$csrf?>"><input type="hidden" name="action" value="news_status"><input type="hidden" name="id" value="<?=$n['id']?>"><input type="hidden" name="date" value="<?=e($day)?>">
<?php if($n['status']==='published'):?><button class="withdraw-button" name="operation" value="withdraw">Снять с публикации</button>
<?php else:?><button class="primary" name="operation" value="publish"><?=$n['status']==='pending'?'Согласовать и опубликовать':'Опубликовать повторно'?></button><?php endif;?>
</form>
<?php endif;?></div></article>
<?php endforeach;?>
</div></main>
<dialog id="article" aria-labelledby="modal-title"><div class="modal-head"><span id="modal-source" class="eyebrow"></span><button id="close" aria-label="Закрыть">✕</button></div><h2 id="modal-title"></h2><p id="modal-text"></p><button id="modal-play" class="primary">▶ Слушать новость</button></dialog>
<?php endif;?>
<?php endif;?></body></html>
