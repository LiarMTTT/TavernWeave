try {
  await import('https://cdn.jsdelivr.net/gh/MagicalAstrogy/MagVarUpdate@571f5d6439fc66415effb6fc45547cec88ab4062/artifact/bundle.js');
} catch (firstError) {
  console.warn('雾港：正在从备用站加载变量框架。', firstError);
  await import('https://testingcf.jsdelivr.net/gh/MagicalAstrogy/MagVarUpdate@571f5d6439fc66415effb6fc45547cec88ab4062/artifact/bundle.js');
}
