'use strict';
const path = require('node:path');
const { packager } = require('@electron/packager');
const metadata = require('../package.json');
const option=process.argv.find(value=>value.startsWith('--platform='));
const platform=option?option.slice('--platform='.length):process.platform;
if(!['linux','win32','darwin'].includes(platform))throw new Error('Use --platform=linux, win32, or darwin.');
packager({
  dir:path.resolve(__dirname,'..'),out:path.resolve(__dirname,'../release',metadata.version),
  name:'KERNOVA Browser',executableName:'kernova-browser',appBundleId:'com.kernova.browser',
  appVersion:metadata.version,electronVersion:metadata.devDependencies.electron,
  platform,arch:'x64',overwrite:true,asar:true,prune:true,
  icon:platform==='win32'?path.resolve(__dirname,'../ui/assets/kernova.ico'):platform==='linux'?path.resolve(__dirname,'../ui/assets/kernova.png'):undefined,
  ignore:[/^\/(?:release|tests|scripts)(?:\/|$)/,/^\/\.git(?:\/|$)/,/\.log$/],
  win32metadata:{CompanyName:'KERNOVA',FileDescription:'KERNOVA Browser developer preview',ProductName:'KERNOVA Browser',OriginalFilename:'kernova-browser.exe'},
}).then(paths=>{for(const output of paths)console.log(output);}).catch(error=>{console.error(error.message);process.exitCode=1;});
