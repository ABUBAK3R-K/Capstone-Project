import com.android.apksig.ApkVerifier;
import java.io.File;
import com.android.apksig.internal.apk.AndroidBinXmlParser;
import java.nio.ByteBuffer;
import java.util.zip.ZipFile;
import java.util.HexFormat;
import java.security.MessageDigest;
class Verify {
  public static void main(String[] args) throws Exception {
    var r = new ApkVerifier.Builder(new File(args[0])).build().verify();
    if (!r.isVerified() || r.getSignerCertificates().size()!=1) throw new Exception(r.getErrors().toString());
    try (var zip = new ZipFile(args[0])) {
      var xml = new AndroidBinXmlParser(ByteBuffer.wrap(zip.getInputStream(zip.getEntry("AndroidManifest.xml")).readAllBytes()));
      boolean correct = false;
      while (xml.next()!=AndroidBinXmlParser.EVENT_END_DOCUMENT) {
        if (xml.getEventType()!=AndroidBinXmlParser.EVENT_START_ELEMENT) continue;
        for(int i=0;i<xml.getAttributeCount();i++){
          var key=xml.getAttributeName(i);
          if(xml.getName().equals("manifest") && key.equals("versionCode")) System.out.println("versionCode "+xml.getAttributeIntValue(i));
          if(xml.getName().equals("manifest") && key.equals("versionName")) System.out.println("versionName "+xml.getAttributeStringValue(i));
          if(xml.getName().equals("manifest") && key.equals("package")) correct="com.cityguide.app".equals(xml.getAttributeStringValue(i));
          if(xml.getName().equals("application") && key.equals("debuggable") && xml.getAttributeBooleanValue(i))throw new Exception("Debuggable");
          if(key.equals("minSdkVersion") || key.equals("targetSdkVersion"))System.out.println(key+" "+xml.getAttributeIntValue(i));
        }
      }
      if(!correct) throw new Exception("Package mismatch");
      System.out.println("com.cityguide.app release");
    }
    var cert = r.getSignerCertificates().get(0);
    if (cert.getSubjectX500Principal().getName().contains("Android Debug")) throw new Exception("Debug key");
    System.out.println("Signature verified, v2="+r.isVerifiedUsingV2Scheme()+" v3="+r.isVerifiedUsingV3Scheme());
    System.out.println("Signer SHA256 "+HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(cert.getEncoded())));
  }
}