package studio.photo;
import android.graphics.*;
import java.util.Random;
final class Effects {
 static void draw(Canvas c, Bitmap b, String mode, float t) {
 int w=c.getWidth(), h=c.getHeight(); c.drawColor(Color.BLACK); Paint p=new Paint(3);
 if(b!=null){float s=Math.max((float)w/b.getWidth(),(float)h/b.getHeight());float x=b.getWidth()*s,y=b.getHeight()*s;c.drawBitmap(b,null,new RectF((w-x)/2,(h-y)/2,(w+x)/2,(h+y)/2),p);}
 Random r=new Random(42);
 if(mode.equals("fire")){for(int i=0;i<100;i++){float x=r.nextFloat()*w,y=h-((r.nextFloat()*h*.55f+t*(30+r.nextFloat()*90))%(h*.55f));float a=(y-h*.45f)/(h*.55f);p.setColor(Color.argb((int)(180*a),255,80+r.nextInt(170),20));c.drawCircle(x,y,2+r.nextFloat()*8,p);}}
 if(mode.equals("lightning") && t%3<.24){Path path=new Path();float x=w*.5f;path.moveTo(x,0);for(int i=1;i<=12;i++){x+=(r.nextFloat()-.5f)*w*.22f;path.lineTo(x,h*i/15f);}p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(12);p.setColor(0x8877AAFF);c.drawPath(path,p);p.setStrokeWidth(3);p.setColor(Color.WHITE);c.drawPath(path,p);}
 }
}
