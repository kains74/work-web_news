<?php
function sources_default(): array {
    return [['id'=>1,'name'=>'Технологии','enabled'=>true],['id'=>2,'name'=>'Наука','enabled'=>true],['id'=>3,'name'=>'Экономика','enabled'=>false]];
}
function news_list(): array {
    $titles = ['Новые возможности искусственного интеллекта','Как меняется цифровая медицина','Исследования в области энергетики','Автоматизация повседневных задач','Перспективы космических исследований','Городские технологии будущего','Современные методы анализа данных','Развитие цифровых сервисов'];
    $out = [];
    foreach ($titles as $i => $title) {
        $out[] = ['id'=>$i+1,'title'=>$title,'source'=>$i%2?'Наука':'Технологии','time'=>sprintf('%02d:00',12-$i),'text'=>"Демонстрационная новость: $title. В этом материале рассматриваются возможные направления развития технологий и их применение на практике. Исследователи и разработчики уделяют внимание качеству данных, удобству использования и надёжности решений.\n\nЭтот текст предназначен для проверки интерфейса. После подключения серверного API здесь появится настоящий материал и его аудиодорожка.",'audio_url'=>null];
    }
    return $out;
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
