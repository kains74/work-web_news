<?php
function sources_default(): array {
    return [['id'=>1,'name'=>'Технологии','enabled'=>true],['id'=>2,'name'=>'Наука','enabled'=>true],['id'=>3,'name'=>'Экономика','enabled'=>false]];
}
// Date of the editorial issue; independent from approval time.
function news_today(): string {
    $tz=new DateTimeZone(getenv('NEWS_TIMEZONE') ?: 'Asia/Yekaterinburg');
    return (new DateTimeImmutable('now',$tz))->format('Y-m-d');
}
function news_date(mixed $value): string {
    if(!is_string($value)||!preg_match('/^\d{4}-\d{2}-\d{2}$/D',$value)) return news_today();
    $date=DateTimeImmutable::createFromFormat('!Y-m-d',$value);
    return $date && $date->format('Y-m-d')===$value ? $value : news_today();
}
function news_default(): array {
    $groups=[
        ['Новые возможности искусственного интеллекта','Как меняется цифровая медицина','Исследования в области энергетики','Автоматизация повседневных задач','Перспективы космических исследований','Городские технологии будущего','Современные методы анализа данных','Развитие цифровых сервисов'],
        ['Цифровые инструменты для образования','Новые подходы к хранению энергии','Как развиваются умные города','Технологии обработки больших данных'],
        ['Исследования в области робототехники','Развитие современных коммуникаций','Инструменты для научных исследований','Перспективы автоматизации производства']
    ];
    $base=new DateTimeImmutable(news_today());
    $out=[];$id=0;
    foreach($groups as $offset=>$titles){
        $date=$base->modify("-$offset days")->format('Y-m-d');
        foreach($titles as $i=>$title){
            $id++;
            $status=$i===count($titles)-1?'pending':($i===count($titles)-2?'withdrawn':'published');
            $out[]=['id'=>$id,'date'=>$date,'title'=>$title,'source'=>$i%2?'Наука':'Технологии','time'=>sprintf('%02d:00',12-$i),'text'=>"Демонстрационная новость: $title. В этом материале рассматриваются возможные направления развития технологий и их применение на практике. Исследователи и разработчики уделяют внимание качеству данных, удобству использования и надёжности решений.\n\nЭтот текст предназначен для проверки интерфейса. После подключения серверного API здесь появится настоящий материал и его аудиодорожка.",'audio_url'=>null,'status'=>$status,'published_at'=>null];
        }
    }
    return $out;
}
function news_storage(?int $id=null, ?string $action=null, ?string $date=null): array {
    $dir=getenv('NEWS_DATA_DIR') ?: '/var/lib/news';
    $path=$dir.'/news.json';
    $lock=fopen($dir.'/news.lock','c+');
    if(!$lock) throw new RuntimeException('News storage unavailable');
    try {
        if(!flock($lock,LOCK_EX)) throw new RuntimeException('News lock unavailable');
        $create=!is_file($path);
        $rows=$create?news_default():json_decode(file_get_contents($path),true,512,JSON_THROW_ON_ERROR);
        if(!is_array($rows)) throw new RuntimeException('Invalid news storage');
        if($id!==null){
            $found=false;
            foreach($rows as &$row){
                if($row['id']!==$id) continue;
                $found=true;
                if($row['date']!==$date) throw new InvalidArgumentException('News date mismatch');
                if($action==='publish' && in_array($row['status'],['pending','withdrawn'],true)){
                    $row['status']='published';$row['published_at']=gmdate('c');
                }elseif($action==='withdraw' && $row['status']==='published'){
                    $row['status']='withdrawn';
                }else throw new DomainException('Invalid news transition');
                break;
            }
            unset($row);
            if(!$found) throw new InvalidArgumentException('Unknown news');
        }
        if($create||$id!==null){
            $json=json_encode($rows,JSON_UNESCAPED_UNICODE|JSON_PRETTY_PRINT|JSON_THROW_ON_ERROR);
            $tmp=tempnam($dir,'news-');
            if($tmp===false) throw new RuntimeException('Cannot create news file');
            try{
                if(file_put_contents($tmp,$json)!==strlen($json)||!rename($tmp,$path)) throw new RuntimeException('Cannot save news');
            }finally{if(is_file($tmp))unlink($tmp);}
        }
        return $rows;
    }finally{flock($lock,LOCK_UN);fclose($lock);}
}
function news_list(string $date,bool $includeUnpublished=false): array {
    $rows=array_values(array_filter(news_storage(),fn($n)=>$n['date']===$date&&($includeUnpublished||$n['status']==='published')));
    usort($rows,fn($a,$b)=>strcmp($b['time'],$a['time'])?:($b['id']<=>$a['id']));
    return $rows;
}
function news_status_label(string $status): string {
    return match($status){'pending'=>'На согласовании','published'=>'Опубликована','withdrawn'=>'Снята с публикации',default=>'Неизвестно'};
}
function sources_access(?int $id=null, ?bool $enabled=null): array {
    $f=fopen('/var/lib/news/sources.json','c+');
    if (!$f) throw new RuntimeException('Storage unavailable');
    try {
        if (!flock($f,LOCK_EX)) throw new RuntimeException('Lock unavailable');
        $raw=stream_get_contents($f);
        $rows=$raw===''?sources_default():json_decode($raw,true,512,JSON_THROW_ON_ERROR);
        if ($id!==null) {
            $found=false;
            foreach($rows as &$row) if($row['id']===$id){$row['enabled']=$enabled;$found=true;}
            unset($row);
            if(!$found) throw new InvalidArgumentException('Unknown source');
            rewind($f); ftruncate($f,0); fwrite($f,json_encode($rows,JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR)); fflush($f);
        }
        return $rows;
    } finally {flock($f,LOCK_UN);fclose($f);}
}
